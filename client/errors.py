class CollectorError(Exception):
    """采集流程内可预期的错误基类。"""


class DeviceOfflineError(CollectorError):
    """ADB 设备不可达。"""


class TemplateError(CollectorError):
    """模板缺失或格式错误。"""


class UploadError(CollectorError):
    """上传失败。"""


class DictionaryError(CollectorError):
    """词典同步或解析失败。"""
