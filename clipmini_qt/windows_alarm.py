"""Optional system alarm. The QML inbox stays available independently."""
import sys
from .diagnostics import failure

APP_ID = "Lenny.Clipmini.Reminders"


def document():
    from winrt.windows.data.xml.dom import XmlDocument
    xml = XmlDocument()
    # Never put private task titles in the system notification history.
    xml.load_xml("""<toast scenario="alarm" duration="long">
      <visual><binding template="ToastGeneric">
        <text>轻记 · 待办提醒</text><text>请在桌面提醒卡中完成或稍后提醒。</text>
      </binding></visual>
      <audio src="ms-winsoundevent:Notification.Reminder" loop="false"/>
      <actions><action activationType="system" arguments="dismiss" content="关闭系统提示"/></actions>
    </toast>""")
    return xml


class WindowsAlarm:
    def __init__(self, backend):
        self.backend = backend
        self.toast = self.notifier = None
        backend.inboxChanged.connect(self.sync)

    def sync(self):
        if self.toast is not None and not self.backend.inbox:
            self.hide()

    def hide(self):
        if self.toast is not None:
            try:
                self.notifier.hide(self.toast)
            except Exception as exc:
                failure(self.backend.log, "alarm.hide", exc)
            self.toast = None

    def show(self):
        if sys.platform != "win32":
            return False
        try:
            import winreg
            from winrt.windows.ui.notifications import ToastNotificationManager, ToastNotification, NotificationSetting
            if self.notifier is None:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\AppUserModelId\\"+APP_ID) as key:
                    winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "Lenny 轻记")
                self.notifier = ToastNotificationManager.create_toast_notifier_with_id(APP_ID)
            if self.notifier.setting != NotificationSetting.ENABLED:
                self.backend.log.info("alarm.disabled")
                return False
            self.hide()
            toast = ToastNotification(document())
            toast.tag = "lenny-due"
            self.notifier.show(toast)
            self.toast = toast
            self.backend.log.info("alarm.requested")
            return True
        except Exception as exc:
            failure(self.backend.log, "alarm.unavailable", exc)
            return False
