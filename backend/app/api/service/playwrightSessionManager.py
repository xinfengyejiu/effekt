# encoding: UTF-8
"""进程内 Playwright 浏览器会话池：每个会话独占工作线程，避免 asyncio 循环内调用 Sync API。"""
from __future__ import unicode_literals

import base64
import logging
import queue
import secrets
import threading
import time
import traceback
from collections import OrderedDict

logger = logging.getLogger(__name__)

MAX_GLOBAL_SESSIONS = 8
SESSION_IDLE_SECONDS = 30 * 60
VIEWPORT = {'width': 1280, 'height': 720}
CMD_TIMEOUT = 90


def filter_selectors(selectors):
    """过滤 loading 遮罩 / Element 动态 id 等不稳定定位。"""
    out = []
    for item in selectors or []:
        if not isinstance(item, dict):
            continue
        value = str(item.get('value') or '')
        if not value:
            continue
        if 'el-loading-mask' in value or 'el-loading-spinner' in value:
            continue
        if value.startswith('#el-id-') or value.startswith('#el-'):
            continue
        out.append(item)
    return out

_LOCATOR_JS = r"""
(params) => {
  const x = params.x, y = params.y;

  function isIgnorable(node) {
    if (!node || node.nodeType !== 1) return true;
    const cls = String(node.className || '');
    const id = String(node.id || '');
    if (/el-loading-mask|el-loading-spinner|v-modal|el-overlay|el-drawer__wrapper/.test(cls)) return true;
    if (/loading-fade|el-popup-parent/.test(cls)) return true;
    if (node.getAttribute('aria-hidden') === 'true' && /mask|overlay|modal/i.test(cls)) return true;
    // Element Plus / Element UI 动态 id，回放必挂
    if (/^el-id-\d+/i.test(id)) return false; // 节点本身可用，但下面不采这个 id
    return false;
  }

  function isUnstableId(id) {
    return !id || /^el-id-\d+/i.test(id) || /^el-\d+$/i.test(id);
  }

  // 穿透 loading / 遮罩，取真实业务节点
  const stack = (document.elementsFromPoint && document.elementsFromPoint(x, y)) || [];
  let hit = null;
  for (let i = 0; i < stack.length; i++) {
    if (!isIgnorable(stack[i])) { hit = stack[i]; break; }
  }
  if (!hit) hit = document.elementFromPoint(x, y);
  if (!hit) return null;

  function isEditable(node) {
    if (!node || node.nodeType !== 1) return false;
    const tag = node.tagName.toLowerCase();
    if (tag === 'textarea' || tag === 'select') return true;
    if (tag === 'input') {
      const t = (node.getAttribute('type') || 'text').toLowerCase();
      return !['button', 'submit', 'reset', 'checkbox', 'radio', 'file', 'image', 'hidden'].includes(t);
    }
    if (node.isContentEditable) return true;
    const role = (node.getAttribute('role') || '').toLowerCase();
    return role === 'textbox' || role === 'searchbox' || role === 'combobox';
  }

  function isCheckable(node) {
    if (!node || node.nodeType !== 1) return false;
    const tag = node.tagName.toLowerCase();
    if (tag === 'input') {
      const t = (node.getAttribute('type') || '').toLowerCase();
      return t === 'checkbox' || t === 'radio';
    }
    const role = (node.getAttribute('role') || '').toLowerCase();
    return role === 'checkbox' || role === 'radio' || role === 'switch';
  }

  // 只做近距离解析，禁止向 body 全局 querySelector（否则任意点击都会误绑到页面某处的 checkbox）
  function resolveTarget(start) {
    let cur = start;
    for (let i = 0; i < 4 && cur && cur !== document.body; i++) {
      if (isCheckable(cur) || isEditable(cur)) return cur;
      if (cur.tagName && cur.tagName.toLowerCase() === 'label' && cur.control) return cur.control;
      cur = cur.parentElement;
    }
    // 仅在当前节点的直接子级找 input（例如点到输入框装饰层）
    if (start && start.children) {
      for (let i = 0; i < start.children.length; i++) {
        const child = start.children[i];
        if (isEditable(child) || isCheckable(child)) return child;
      }
    }
    return start;
  }

  let el = resolveTarget(hit);

  function cssPath(node) {
    if (!node || node.nodeType !== 1) return '';
    if (node.id) return '#' + CSS.escape(node.id);
    const parts = [];
    while (node && node.nodeType === 1 && parts.length < 5) {
      let part = node.tagName.toLowerCase();
      if (node.classList && node.classList.length) {
        const cls = Array.from(node.classList).slice(0, 2).map(c => '.' + CSS.escape(c)).join('');
        part += cls;
      }
      const parent = node.parentElement;
      if (parent) {
        const siblings = Array.from(parent.children).filter(c => c.tagName === node.tagName);
        if (siblings.length > 1) {
          part += ':nth-of-type(' + (siblings.indexOf(node) + 1) + ')';
        }
      }
      parts.unshift(part);
      if (node.id) break;
      node = parent;
    }
    return parts.join(' > ');
  }
  function xpath(node) {
    if (!node) return '';
    if (node.id) return '//*[@id="' + node.id + '"]';
    const segs = [];
    while (node && node.nodeType === 1) {
      let ix = 1;
      let sib = node.previousElementSibling;
      while (sib) {
        if (sib.tagName === node.tagName) ix++;
        sib = sib.previousElementSibling;
      }
      segs.unshift(node.tagName.toLowerCase() + '[' + ix + ']');
      node = node.parentElement;
      if (segs.length > 6) break;
    }
    return '/' + segs.join('/');
  }

  const tag = el.tagName.toLowerCase();
  const editable = isEditable(el);
  const checkable = isCheckable(el);
  const text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().slice(0, 80);
  const role = el.getAttribute('role') || '';
  const testid = el.getAttribute('data-testid') || el.getAttribute('data-test') || '';
  const name = el.getAttribute('name') || '';
  const placeholder = el.getAttribute('placeholder') || '';
  const type = el.getAttribute('type') || '';
  const checkedBefore = !!(el.checked || el.getAttribute('aria-checked') === 'true');
  const selectors = [];
  if (testid) selectors.push({strategy: 'testid', value: '[data-testid="' + testid + '"]', score: 100});
  if (el.id && !isUnstableId(el.id)) selectors.push({strategy: 'css', value: '#' + CSS.escape(el.id), score: 95});
  if (placeholder) selectors.push({strategy: 'css', value: tag + '[placeholder="' + placeholder.replace(/"/g, '\\"') + '"]', score: 90});
  if (name && (checkable || editable || tag === 'button' || tag === 'a')) {
    selectors.push({strategy: 'css', value: tag + '[name="' + name.replace(/"/g, '\\"') + '"]', score: 88});
  }
  if (checkable && type) {
    selectors.push({strategy: 'css', value: 'input[type="' + type + '"]' + (name ? '[name="' + name.replace(/"/g, '\\"') + '"]' : ''), score: 86});
  }
  if (role && text) selectors.push({strategy: 'role', value: role + '||' + text.slice(0, 40), score: 82});
  // 文本按钮 / 链接
  if ((tag === 'button' || tag === 'a' || role === 'button') && text) {
    selectors.push({strategy: 'text', value: text.slice(0, 40), score: 78});
  }
  const css = cssPath(el);
  if (css && !/el-loading-mask|el-loading-spinner/.test(css)) {
    selectors.push({strategy: 'css', value: css, score: 70});
  }
  const xp = xpath(el);
  if (xp && !/el-loading-mask|el-loading-spinner/.test(xp)) {
    selectors.push({strategy: 'xpath', value: xp, score: 50});
  }
  selectors.sort((a, b) => b.score - a.score);
  const rect = el.getBoundingClientRect();

  return {
    tag, text, role, testid, name, placeholder, type, editable, checkable,
    checked: checkedBefore,
    checkedBefore,
    ignoredHit: isIgnorable(hit),
    selectors,
    rect: {x: rect.x, y: rect.y, width: rect.width, height: rect.height}
  };
}
"""


class LiveBrowserSession(object):
    """所有 Playwright Sync 调用都在会话专属线程执行。"""

    def __init__(self, session_key, base_url):
        self.session_key = session_key
        self.base_url = base_url
        self.recording = False
        self.last_active = time.time()
        self.viewport = dict(VIEWPORT)
        self.error = ''
        self.user_id = None
        self._cmd_q = queue.Queue()
        self._ready = threading.Event()
        self._closed = False
        self._thread = threading.Thread(
            target=self._worker_loop,
            name='pw-session-{}'.format(session_key[:8]),
            daemon=True,
        )
        self._thread.start()
        if not self._ready.wait(timeout=CMD_TIMEOUT):
            self.error = 'browser boot timeout'
            raise RuntimeError(self.error)
        if self.error:
            raise RuntimeError(self.error)

    def _worker_loop(self):
        playwright = None
        browser = None
        context = None
        page = None
        try:
            from playwright.sync_api import sync_playwright
            playwright = sync_playwright().start()
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(
                viewport=self.viewport,
                ignore_https_errors=True,
            )
            page = context.new_page()
            page.goto(self.base_url, wait_until='domcontentloaded', timeout=60000)
            self.last_active = time.time()
            self._ready.set()
        except Exception as exc:
            self.error = str(exc)
            logger.exception('playwright worker boot failed')
            self._ready.set()
            return

        while True:
            item = self._cmd_q.get()
            if item is None:
                break
            cmd, args, kwargs, result_q = item
            try:
                self.last_active = time.time()
                if cmd == 'close':
                    result_q.put((True, None))
                    break
                if cmd == 'screenshot_b64':
                    quality = kwargs.get('quality', 62)
                    raw = page.screenshot(type='jpeg', quality=quality, full_page=False)
                    result_q.put((True, base64.b64encode(raw).decode('ascii')))
                elif cmd == 'current_url':
                    result_q.put((True, page.url))
                elif cmd == 'navigate':
                    url = args[0]
                    page.goto(url, wait_until='domcontentloaded', timeout=60000)
                    result_q.put((True, page.url))
                elif cmd == 'click_at':
                    x, y, display_width, display_height = args
                    result_q.put((True, self._do_click(page, x, y, display_width, display_height)))
                elif cmd == 'fill_at':
                    x, y, display_width, display_height, value, secret = args
                    result_q.put((True, self._do_fill(page, x, y, display_width, display_height, value, secret)))
                elif cmd == 'wheel_at':
                    x, y, display_width, display_height, delta_x, delta_y = args
                    result_q.put((True, self._do_wheel(page, x, y, display_width, display_height, delta_x, delta_y)))
                elif cmd == 'replay_one':
                    result_q.put((True, self._do_replay_one(page, args[0], args[1] if len(args) > 1 else 0)))
                elif cmd == 'replay_steps':
                    # 兼容旧调用：仍逐步执行，便于队列中插入截帧
                    steps = args[0] or []
                    results = []
                    for i, step in enumerate(steps):
                        item = self._do_replay_one(page, step, i)
                        results.append(item)
                        if not item.get('ok'):
                            break
                    result_q.put((True, results))
                else:
                    result_q.put((False, 'unknown command: {}'.format(cmd)))
            except Exception as exc:
                logger.exception('playwright cmd failed: %s', cmd)
                result_q.put((False, str(exc)))

        try:
            if context:
                context.close()
        except Exception:
            pass
        try:
            if browser:
                browser.close()
        except Exception:
            pass
        try:
            if playwright:
                playwright.stop()
        except Exception:
            pass
        self._closed = True

    def _scale(self, x, y, display_width, display_height):
        vw = self.viewport['width']
        vh = self.viewport['height']
        sx = max(0, min(vw - 1, int(float(x) * vw / max(float(display_width), 1))))
        sy = max(0, min(vh - 1, int(float(y) * vh / max(float(display_height), 1))))
        return sx, sy

    def _do_click(self, page, x, y, display_width, display_height):
        """先采集定位（避免点后 loading 遮罩污染），再坐标点击。"""
        sx, sy = self._scale(x, y, display_width, display_height)
        info = {}
        try:
            info = page.evaluate(_LOCATOR_JS, {'x': sx, 'y': sy}) or {}
        except Exception:
            info = {}
        if info.get('selectors'):
            info['selectors'] = filter_selectors(info.get('selectors'))
        page.mouse.click(sx, sy)
        try:
            page.wait_for_load_state('domcontentloaded', timeout=2000)
        except Exception:
            pass
        # 等 loading 遮罩消失，便于后续截图/步骤可读
        try:
            page.locator('.el-loading-mask').first.wait_for(state='hidden', timeout=3000)
        except Exception:
            pass
        time.sleep(0.05)
        if info.get('checkable') and not info.get('checkedBefore'):
            for item in (info.get('selectors') or [])[:2]:
                try:
                    locator = self._resolve_locator(page, item)
                    if locator is None:
                        continue
                    locator.first.check(timeout=800, force=True)
                    info['checked'] = True
                    break
                except Exception:
                    continue
        shot = base64.b64encode(page.screenshot(type='jpeg', quality=55, full_page=False)).decode('ascii')
        return {
            'pageX': sx,
            'pageY': sy,
            'url': page.url,
            'element': info,
            'editable': bool(info.get('editable')),
            'checkable': bool(info.get('checkable')),
            'checked': info.get('checked'),
            'screenshotB64': shot,
        }

    def _do_fill(self, page, x, y, display_width, display_height, value, secret=False):
        sx, sy = self._scale(x, y, display_width, display_height)
        info = {}
        try:
            info = page.evaluate(_LOCATOR_JS, {'x': sx, 'y': sy}) or {}
        except Exception:
            info = {}
        if info.get('selectors'):
            info['selectors'] = filter_selectors(info.get('selectors'))
        page.mouse.click(sx, sy)
        filled = False
        for item in (info.get('selectors') or [])[:2]:
            try:
                locator = self._resolve_locator(page, item)
                if locator is None:
                    continue
                locator.first.fill(str(value or ''), timeout=1200)
                filled = True
                break
            except Exception:
                continue
        if not filled:
            page.keyboard.press('Control+A')
            page.keyboard.type(str(value or ''), delay=12)
        shot = base64.b64encode(page.screenshot(type='jpeg', quality=55, full_page=False)).decode('ascii')
        return {
            'pageX': sx,
            'pageY': sy,
            'url': page.url,
            'element': info,
            'editable': True,
            'screenshotB64': shot,
            'secret': bool(secret),
        }

    def _do_wheel(self, page, x, y, display_width, display_height, delta_x, delta_y):
        sx, sy = self._scale(x, y, display_width, display_height)
        # move then wheel so nested scroll containers under cursor also receive it
        page.mouse.move(sx, sy)
        dx = int(delta_x or 0)
        dy = int(delta_y or 0)
        if dx or dy:
            page.mouse.wheel(dx, dy)
            time.sleep(0.08)
        shot = base64.b64encode(page.screenshot(type='jpeg', quality=55, full_page=False)).decode('ascii')
        return {
            'pageX': sx,
            'pageY': sy,
            'url': page.url,
            'screenshotB64': shot,
            'deltaX': dx,
            'deltaY': dy,
        }

    def _resolve_locator(self, page, primary):
        if not primary:
            return None
        strategy = primary.get('strategy') or 'css'
        value = primary.get('value') or ''
        if not value:
            return None
        if strategy == 'xpath':
            return page.locator('xpath=' + value)
        if strategy == 'role' and '||' in value:
            role, name = value.split('||', 1)
            return page.get_by_role(role, name=name)
        if strategy == 'text':
            return page.get_by_text(value, exact=False)
        return page.locator(value)

    def _wait_page_settled(self, page):
        try:
            page.wait_for_load_state('domcontentloaded', timeout=2500)
        except Exception:
            pass
        # 仅当存在可见 loading 时才等，避免空 locator 拖时间
        try:
            if page.locator('.el-loading-mask:visible').count() > 0:
                page.locator('.el-loading-mask:visible').first.wait_for(state='hidden', timeout=2500)
        except Exception:
            pass
        time.sleep(0.05)

    def _replay_action_with_selectors(self, page, action, selectors, value):
        last_err = None
        clean = filter_selectors(selectors)[:3]
        for item in clean:
            try:
                locator = self._resolve_locator(page, item)
                if locator is None:
                    continue
                target = locator.first
                if action == 'click':
                    target.click(timeout=2500)
                    self._after_interaction(page)
                elif action == 'fill':
                    target.fill(str(value or ''), timeout=2500)
                    self._after_interaction(page, short=True)
                else:
                    target.wait_for(state='visible', timeout=2500)
                return True, 'ok via {}'.format(item.get('strategy'))
            except Exception as exc:
                last_err = exc
                continue
        return False, last_err

    def _after_interaction(self, page, short=False):
        """交互后等页面跳转/渲染，便于回放时截帧跟上。"""
        try:
            page.wait_for_load_state('domcontentloaded', timeout=3500 if not short else 1200)
        except Exception:
            pass
        self._wait_page_settled(page)
        time.sleep(0.12 if short else 0.22)

    def _do_replay_one(self, page, step, idx=0):
        step = step or {}
        action = (step.get('action') or '').strip()
        selectors = step.get('selectors') or []
        raw = step.get('rawEvent') or step.get('raw_event') or {}
        item = {
            'seq': step.get('seq', idx + 1),
            'action': action,
            'ok': False,
            'message': '',
            'url': '',
        }
        try:
            if action == 'navigate':
                url = step.get('inputValue') or step.get('input_value') or self.base_url
                page.goto(url, wait_until='domcontentloaded', timeout=60000)
                self._after_interaction(page)
                item['ok'] = True
                item['message'] = 'navigated'
            elif action in ('click', 'fill', 'assert_visible'):
                self._wait_page_settled(page)
                ok, detail = self._replay_action_with_selectors(
                    page,
                    action,
                    selectors,
                    step.get('inputValue') or step.get('input_value'),
                )
                if ok:
                    item['ok'] = True
                    item['message'] = detail if isinstance(detail, str) else 'ok'
                else:
                    # 坐标兜底（录制时写入的 pageX/pageY）
                    px = raw.get('pageX')
                    py = raw.get('pageY')
                    if action == 'click' and px is not None and py is not None:
                        page.mouse.click(int(px), int(py))
                        self._after_interaction(page)
                        item['ok'] = True
                        item['message'] = 'ok via coordinates'
                    elif action == 'fill' and px is not None and py is not None:
                        page.mouse.click(int(px), int(py))
                        page.keyboard.press('Control+A')
                        page.keyboard.type(
                            str(step.get('inputValue') or step.get('input_value') or ''),
                            delay=12,
                        )
                        self._after_interaction(page, short=True)
                        item['ok'] = True
                        item['message'] = 'ok via coordinates fill'
                    else:
                        raise detail or RuntimeError('无可用定位器')
            else:
                item['message'] = 'unsupported action'
        except Exception as exc:
            item['ok'] = False
            item['message'] = str(exc)
        try:
            item['url'] = page.url
        except Exception:
            pass
        return item

    def _call(self, cmd, *args, **kwargs):
        if self._closed and cmd != '__boot__':
            raise RuntimeError('browser session closed')
        timeout = kwargs.pop('timeout', CMD_TIMEOUT)
        result_q = queue.Queue(maxsize=1)
        self._cmd_q.put((cmd, args, kwargs, result_q))
        try:
            ok, payload = result_q.get(timeout=timeout)
        except queue.Empty:
            raise RuntimeError('playwright command timeout: {}'.format(cmd))
        if not ok:
            raise RuntimeError(payload or 'playwright command failed')
        return True, payload

    def touch(self):
        self.last_active = time.time()

    def close(self):
        if self._closed:
            return
        try:
            self._cmd_q.put(None)
            self._thread.join(timeout=10)
        except Exception:
            logger.warning('close session join failed\n%s', traceback.format_exc())
        self._closed = True

    def screenshot_b64(self, quality=62):
        self.touch()
        _ok, data = self._call('screenshot_b64', quality=quality)
        return data

    def current_url(self):
        self.touch()
        _ok, data = self._call('current_url')
        return data

    def navigate(self, url):
        self.touch()
        _ok, data = self._call('navigate', url)
        return data

    def click_at(self, x, y, display_width, display_height):
        self.touch()
        _ok, data = self._call('click_at', x, y, display_width, display_height)
        return data

    def fill_at(self, x, y, display_width, display_height, value, secret=False):
        self.touch()
        _ok, data = self._call('fill_at', x, y, display_width, display_height, value, secret)
        return data

    def wheel_at(self, x, y, display_width, display_height, delta_x=0, delta_y=0):
        self.touch()
        _ok, data = self._call('wheel_at', x, y, display_width, display_height, delta_x, delta_y)
        return data

    def replay_one_step(self, step, idx=0):
        self.touch()
        _ok, item = self._call('replay_one', step, idx, timeout=90)
        return item

    def replay_steps(self, steps):
        """逐步下发到工作线程，步骤之间可插入 screenshot，前端截帧才能跟着流动。"""
        self.touch()
        results = []
        for idx, step in enumerate(steps or []):
            item = self.replay_one_step(step, idx)
            results.append(item)
            if not item.get('ok'):
                break
        return results


class PlaywrightSessionManager(object):
    _lock = threading.RLock()
    _sessions = OrderedDict()
    _db_map = {}

    # 供 uiRecordService 等外部调用
    _filter_selectors = staticmethod(filter_selectors)

    @classmethod
    def create(cls, db_session_id, base_url, user_id=None):
        with cls._lock:
            cls._cleanup_locked()
            if user_id is not None:
                for key, live in list(cls._sessions.items()):
                    if getattr(live, 'user_id', None) == user_id:
                        cls._close_key_locked(key)
            if len(cls._sessions) >= MAX_GLOBAL_SESSIONS:
                oldest = next(iter(cls._sessions))
                cls._close_key_locked(oldest)
            session_key = secrets.token_hex(16)
            live = LiveBrowserSession(session_key, base_url)
            live.user_id = user_id
            cls._sessions[session_key] = live
            cls._db_map[int(db_session_id)] = session_key
            return session_key

    @classmethod
    def get_by_db_id(cls, db_session_id):
        with cls._lock:
            key = cls._db_map.get(int(db_session_id))
            if not key:
                return None
            return cls._sessions.get(key)

    @classmethod
    def close_by_db_id(cls, db_session_id):
        with cls._lock:
            key = cls._db_map.pop(int(db_session_id), None)
            if key:
                cls._close_key_locked(key)

    @classmethod
    def _close_key_locked(cls, key):
        live = cls._sessions.pop(key, None)
        if live:
            try:
                live.close()
            except Exception:
                pass
        for db_id, k in list(cls._db_map.items()):
            if k == key:
                cls._db_map.pop(db_id, None)

    @classmethod
    def _cleanup_locked(cls):
        now = time.time()
        for key, live in list(cls._sessions.items()):
            if now - live.last_active > SESSION_IDLE_SECONDS:
                cls._close_key_locked(key)
