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

    async def _dismiss_overlays(self):
        dismiss_selectors = [
            'button:has-text("我知道了")',
            'button:has-text("知道了")',
            'button:has-text("跳过")',
            'button:has-text("下一步")',
            'button:has-text("开始使用")',
            'button:has-text("完成")',
            'button:has-text("关闭")',
            'button:has-text("确定")',
            'button:has-text("确认")',
            'button:has-text("Got it")',
            'button:has-text("Skip")',
            'button:has-text("Next")',
            'button:has-text("Done")',
            'button:has-text("Close")',
            'button:has-text("OK")',
            'button:has-text("OK, got it")',
            '.modal-close',
            '.dialog-close',
            '[class*="close-btn"]',
            '[class*="closeBtn"]',
            '[aria-label="Close"]',
            '[aria-label="关闭"]',
            'button.ant-modal-close',
            '.n-dialog__close',
            '.n-modal__close',
            '.n-modal-mask',
            '.ant-modal-mask',
            '.v-overlay--active',
        ]
        dismissed = 0
        for selector in dismiss_selectors:
            try:
                elements = await self.page.query_selector_all(selector)
                for el in elements:
                    if await el.is_visible():
                        await el.click()
                        dismissed += 1
                        await asyncio.sleep(0.3)
            except Exception:
                continue

        # multi-step guides: recurse to catch sequential popups
        if dismissed > 0:
            logger.log_browser_action(self.name, "overlays_dismissed", {"count": dismissed})
            await asyncio.sleep(0.5)
            await self._dismiss_overlays()

    async def _wait_for_input_ready(self, timeout: int = 30):
        start = datetime.now()
        while (datetime.now() - start).seconds < timeout:
            input_el = await self._get_input_element()
            if input_el:
                try:
                    mask_selectors = ['.n-modal-mask', '.ant-modal-mask', '.v-overlay--active', '[class*="modal-mask"]']
                    for sel in mask_selectors:
                        mask = await self.page.query_selector(sel)
                        if mask and await mask.is_visible():
                            await self._dismiss_overlays()
                            await asyncio.sleep(0.5)
                            break
                except Exception:
                    pass
                return input_el
            await asyncio.sleep(0.5)
        return None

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
            'button.send-button',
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
                await self._dismiss_overlays()
                input_el = await self._get_input_element()
                if input_el:
                    await self._dismiss_overlays()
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

    async def _wait_for_response(self, message_count_before: int = 0, timeout: int = 120) -> str:
        await asyncio.sleep(2)

        start_time = datetime.now()
        last_response = ""
        stable_count = 0

        response_selectors = [
            'div.ai-text .markdown-body',
        ]

        while (datetime.now() - start_time).seconds < timeout:
            try:
                for selector in response_selectors:
                    try:
                        elements = await self.page.query_selector_all(selector)
                        if elements and len(elements) > 0:
                            if len(elements) <= message_count_before:
                                continue

                            last_element = elements[-1]
                            text = await last_element.inner_text()
                            if text and len(text) > len(last_response):
                                last_response = text
                                stable_count = 0
                            elif text and text == last_response:
                                stable_count += 1
                    except Exception:
                        continue

                if last_response and stable_count > 6:
                    logger.log_browser_action(self.name, "response_complete", {
                        "response_length": len(last_response)
                    })
                    return last_response

                await asyncio.sleep(0.5)

            except Exception as e:
                logger.log_error(self.name, "response_wait_error", str(e))
                await asyncio.sleep(0.5)

        if last_response:
            return last_response

        screenshot_path = self.data_dir / f"response_timeout_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        await self.page.screenshot(path=str(screenshot_path))
        logger.log_error(self.name, "response_timeout", "Response timeout", {
            "screenshot": str(screenshot_path),
            "selectors_tried": response_selectors,
        })
        raise Exception("Response timeout")

    async def get_current_messages_count(self) -> int:
        try:
            elements = await self.page.query_selector_all('div.ai-text')
            return len(elements) if elements else 0
        except Exception:
            return 0

    async def send_message(self, message: str) -> str:
        await self.ensure_browser()
        await self._dismiss_overlays()

        message_count_before = await self.get_current_messages_count()

        input_el = await self._wait_for_input_ready()
        if not input_el:
            screenshot_path = self.data_dir / f"debug_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            await self.page.screenshot(path=str(screenshot_path))
            logger.log_error(self.name, "input_not_found", "Cannot find input element", {
                "screenshot": str(screenshot_path)
            })
            raise Exception("Cannot find input element")

        _, images = self._extract_images_from_message(message)

        if images:
            logger.log_browser_action(self.name, "images_detected", {"count": len(images)})
            await self._upload_images(images)
            await asyncio.sleep(0.5)
            message_to_send = self._remove_images_from_json(message)
        else:
            message_to_send = message

        tag_name = await input_el.evaluate("el => el.tagName.toLowerCase()")

        if tag_name == "textarea":
            await input_el.fill(message_to_send)
        else:
            await input_el.click()
            await asyncio.sleep(0.2)
            await self.page.keyboard.type(message_to_send, delay=10)

        logger.log_browser_action(self.name, "message_typed", {"message_length": len(message_to_send)})

        await asyncio.sleep(0.3)

        send_btn = await self._get_send_button()
        if send_btn:
            await send_btn.click()
        else:
            await self.page.keyboard.press("Enter")

        logger.log_browser_action(self.name, "message_sent", {})

        response = await self._wait_for_response(message_count_before)
        return response
