# 率土之滨 敌情情报库 · 采集客户端

Windows + MuMu 模拟器（1280×720）采集同盟战报，OCR/图标识别后本地校对并批量上传。

## 安装
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

首次使用 PaddleOCR 会自动下载中文模型；模拟器需开启 ADB 调试。

## 配置
复制 `config/app.example.yaml` 为 `config/app.yaml`，填入上传地址、密钥、HMAC 密钥。

## 校准模板
用真实截图调整 `config/boards/attack.json` 的归一化区域，直至裁切正确：
- `fields` / `icon_regions` 相对**单张卡片裁剪图**归一化；
- `end_marker.region` / `scroll` 相对**整屏截图**归一化（占位值，联调时补真实坐标）。

## 运行
```powershell
shuaitu-collect --config config/app.yaml --board attack
```

整批采集后进入本地校对页（默认 http://127.0.0.1:8765，仅本机）：修改/删除低置信条目，点「完成校对并提交」（或等待 `review_timeout_seconds` 超时）后自动写入 SQLite 并批量上传。

## 已知限制
- 到底检测当前为占位（恒不结束），会滚满 `max_cards_per_board`，需接入真实「到底」图标模板。
- 兵种图标候选模板需在联调时注入，否则兵种标签为空。
- 采集结果不去重；跨批次由服务端按签名去重。
