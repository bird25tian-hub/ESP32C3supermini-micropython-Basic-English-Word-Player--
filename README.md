# ESP32-C3-Basic-English-Word-Player-ESP32C3supermini-MicroPython
ESP32-C3 Basic English Word Player 基于 ESP32-C3 与 MicroPython 的便携式英语词条学习与语音点读机。支持分类词表浏览、.wav 语音播放、学习进度保存以及接充电宝上电自动运行。
ESP32-C3 Basic English Word Player
基于 ESP32-C3 与 MicroPython 的便携式英语词条学习与语音点读机。支持分类词表浏览、.wav 语音播放、学习进度保存以及接充电宝上电自动运行。
核心功能
分类词条与点读播报：按分类读取词表与编号音频（如 0001.wav），屏幕同步显示词条与状态，支持单次播放与重播。
双键快捷操作：两颗按键即可完成切换词条、切换分类、重播与回退分类，单手即可操作。
倾听与复现训练（扩展思路）：结合语音朗读与重播，适合把“看词—听音—跟读/复听”串成闭环；若后续扩展听写/听辨或语音提示，可在现有播放与按键状态机上平滑叠加。
共享 SPI 总线稳健读写：TFT 屏幕与 SD 卡共用 SPI 总线时，通过片选（CS）隔离、合理控制 SPI 速率与读卡重试，减少 [Errno 5] EIO 报错。
进度记忆与充电宝自启：自动记录当前分类与词条位置；在 main.py 末尾加入启动保护后，接充电宝上电即可自动运行。
850 词学习法
词库组织参考 Basic English（基础英语，850 词） 体系，用精简的高频核心词覆盖日常表达：
先抓高频核心，控制初期负担：围绕操作词、方位/方向词、常用名词、属性/反义词及句型改写分批推进，避免一开始背诵冷门长词。
用组合代替死记：借助核心词与句型搭配表达更丰富的意思，先建立顺畅输出与理解框架，再逐步扩词。
听读结合、随时重播：看到词条 immediately 听标准发音并跟读，遇到生词或难点随时长按重播强化听觉记忆。
接线图
                        +-----------------------+
                        |     ESP32-C3 开发板    |
                        +-----------------------+
                          |     |     |     |
         +----------------+     |     |     +----------------+
         |  SPI(1) 共享总线    |     |     |  I2S 音频输出    |
         v                      |     |     v                |
  +-------------+               |     |  +---------------+  |
  | SCK  -> GP4 |               |     |  | BCLK -> GP1   |  |
  | MOSI -> GP6 |               |     |  | LRCK -> GP0   |  |
  | MISO -> GP5 |               |     |  | DIN  -> GP2   |  |
  +-------------+               |     |  +---------------+  |
     |        |                 |     |          |           |
     |        |                 |     |          v           |
     |        |                 |     |     [I2S 功放/喇叭]   |
     |        |                 |     |                        |
     v        v                 |     +---> [按键: 分类 GP21] |
[ST7735]  [SD 卡模块]           +---------> [按键: 词条 GP8]  |
CS->GP10  CS->GP7                                            |
DC->GP3                                                      |
RST->GP20                                                    |
                                                             |
电源：USB / 5V 充电宝 ---> 5V / GND（注意共地与 3.3V 供电稳定）
目录结构
项目根目录 / SD 卡
├── main.py                  # 硬件初始化、按键控制、SD 卡挂载与主循环
├── mod_enhancements.py      # 分类解析、词表加载、进度读写、界面渲染与 WAV 偏移查找
└── /sd/dict/                # SD 卡词库根目录
    ├── 01_operations/
    │   ├── list.txt
    │   └── 0001.wav
    ├── 02_general/
    ├── 03_picturable/
    ├── 04_qualities/
    ├── 05_opposites/
    └── 06_sentence/
安装与使用
1. 安装 MicroPython
下载适用于 ESP32-C3 的 MicroPython 固件（.bin）。
将开发板接上电脑，使用 esptool 擦除并烧录固件：
esptool.py --chip esp32c3 --port COMx erase_flash
esptool.py --chip esp32c3 --port COMx write_flash -z 0x0 ESP32_GENERIC_C3-xxx.bin
2. 上传代码与词库
使用 MicroPico（VS Code）或 mpremote 将 main.py 与 mod_enhancements.py 上传到 ESP32-C3。
将准备好的 /dict 文件夹放入 SD 卡根目录（挂载后路径为 /sd/dict），插入卡槽。
3. 运行与接充电宝自启
串口调试：在 REPL 中执行 import main 后调用 main.run()，观察日志与按键响应。
接充电宝自动运行：在 main.py 最末尾保留 if __name__ == "__main__": 保护循环（捕获异常并短延时恢复），保存上传后拔掉电脑线、接充电宝上电即可自动启动。
