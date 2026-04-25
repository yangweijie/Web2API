from datetime import datetime
import asyncio

from .doubao import DoubaoPlatform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from logger import logger


class QuanlingPlatform(DoubaoPlatform):
    name = "quanling"
    url = "https://pc.quanlingai.com/chat/new"

    async def _get_input_element(self):
        selectors = [
            'textarea.n-input__textarea-el',
            'textarea[placeholder*="输入"]',
            'textarea[placeholder*="发送"]',
            'textarea[placeholder*="问"]',
            'textarea[placeholder*="Message"]',
            'div[contenteditable="true"]:not([role="button"])',
            '.n-input textarea',
            '.chat-input textarea',
            '#chat-input',
            '[data-testid="chat-input"]',
        ]
        for selector in selectors:
            try:
                el = await self.page.query_selector(selector)
                if el:
                    is_visible = await el.is_visible()
                    if is_visible:
                        box = await el.bounding_box()
                        if box and box["width"] > 100:
                            logger.log_browser_action(self.name, "input_found", {"selector": selector})
                            return el
            except Exception:
                continue
        return None

    async def _get_send_button(self):
        selectors = [
            'button.n-button--primary',
            'button[type="submit"]',
            'button:has-text("发送")',
            'button:has-text("提交")',
            'button[aria-label*="发送"]',
            'button[aria-label*="Send"]',
            'button:has-text("Send")',
        ]
        for selector in selectors:
            try:
                el = await self.page.query_selector(selector)
                if not el:
                    continue
                is_visible = await el.is_visible()
                if not is_visible:
                    continue
                is_disabled = await el.is_disabled()
                if is_disabled:
                    continue
                return el
            except Exception:
                continue
        return None

    async def wait_for_login(self, timeout: int = 300):
        start_time = datetime.now()
        while (datetime.now() - start_time).seconds < timeout:
            try:
                input_el = await self._get_input_element()
                if input_el:
                    logger.log_browser_action(self.name, "login_detected", {})
                    return True

                login_indicators = [
                    'button:has-text("微信")',
                    'button:has-text("微信登录")',
                    'button:has-text("短信")',
                    'button:has-text("验证码")',
                    'button:has-text("登录")',
                    'button:has-text("Login")',
                ]
                for indicator in login_indicators:
                    el = await self.page.query_selector(indicator)
                    if el:
                        is_visible = await el.is_visible()
                        if is_visible:
                            logger.log_browser_action(self.name, "login_required", {"indicator": indicator})
                            break

            except Exception as e:
                logger.log_browser_action(self.name, "login_check_error", {"error": str(e)})
            await asyncio.sleep(2)

        logger.log_error(self.name, "login_timeout", "Login timeout", {"timeout": timeout})
        return False
