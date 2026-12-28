# 人生任务系统 LifeQuest

游戏化的桌面任务工具：浮窗、番茄钟、倒计时提醒、AI 导入课程大纲、积分、周/月回顾。
五大板块：主业、副业、身体、人际、生活。

## 生成 EXE（Windows，只需做一次）
1. 从 https://www.python.org/downloads/ 安装 Python，安装第一步勾选 Add python.exe to PATH。
2. 解压本项目，双击 build_exe.bat，保持联网，等几分钟。
3. 打开 dist 文件夹，双击 LifeQuest.exe。

## 使用
- 设置 → 填写 API Key（在 https://platform.deepseek.com 申请）。
- 倒计时 → 导入大纲（PDF / TXT / MD），核对日期后确认。

## 隐私
life_data.json 保存你的记录和 API Key，不要上传或发给别人。
导入的大纲和回顾数据会发送给 DeepSeek。
