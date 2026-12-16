# ESP32C3supermini-Basic-English-Word-Player-MicroPython-英语单词学习机
ESP32-C3 Super Mini Basic English Word Player
基于 ESP32-C3 Super Mini 与 MicroPython 的便携式英语单词学习机。支持分类词表浏览、.wav 语音播放、学习进度保存以及接充电宝上电自动运行。

1. 核心功能

词条分类与单词播报：一级单词分类切换和逐个单词播放音频（如 0001.wav），屏幕同步显示词条与状态，支持单次播放与重播。
双键快捷操作：两颗按键    A 短按切换下一个单词分类    B 短按下一个单词 长按重复当前单词
共享 SPI 总线稳健读写：TFT 屏幕与 SD 卡共用 ESP32-C3 Super Mini 的 SPI 总线时，通过片选（CS）隔离、合理控制 SPI 速率与读卡重试，减少 [Errno 5] EIO 报错。
进度记忆与充电宝自启：自动记录当前分类与词条位置；在 main.py 末尾加入启动保护后，接充电宝上电即可自动运行。

2. 第一性原理与“英语蒸馏”逻辑

传统英语学习效率低下的核心原因在于同义词冗余与过早引入复杂语法。母语者在日常交流中，80% 以上的表达实际上依赖于极少数高频“算子词”（功能词、核心动词、介词/助词）对基础名词的动态组合。
本词集基于英国语言学家 Charles Kay Ogden 的 Basic English（基础英语） 理论，构建出“最小闭环语言系统”：
英语核心引擎：18 个算子动词 + 20 个空间介词 + 800 基础词。
当前版本说明：现版本单词量不是全部，待后期补满。

3. 安装与使用

3.1 安装 MicroPython

  3.1.1下载适用于 ESP32-C3 Super Mini 的 MicroPython 固件（ESP32_GENERIC_C3-20260406-v1.28.0.bin）。
   
  3.1.2安装esptool   
    powershell命令中运行

    pip install esptool

  3.1.3写入固件

    python -m esptool --chip esp32c3 --port COM7 --baud 460800 write-flash -z 0x0 C:\Users\00\Downloads\ESP32_GENERIC_C3-20260406-v1.28.0.bin

（

格式化（Format） Flash

    import os, flashbdev

    os.VfsLfs2.mkfs(flashbdev.bdev)


查看已经上传的文件：

    import os

    os.listdir()

删除全部文件

    import os; [os.remove(f) for f in os.listdir()]

查看main.py内容：

    with open('main.py', 'r') as f:

      print(f.read())

读取大的文件 逐行打印：

    with open('main.py', 'r') as f:

      for line in f:
    
        print(line, end='')

）



3.2 上传代码与词库

使用 MicroPico（VS Code） 将 main.py、sdcard.py、st7735.py、mod_enhancements.py 上传到 ESP32-C3 Super Mini  选择 upload file to board 。（edge-tts.py 作用是将指定文件夹中的 list.txt 逐行转录成 .wav）。
将解压好的 /dict 文件夹放入 SD 卡根目录（挂载后路径为 /sd/dict），插入卡槽。

3.3 运行与接充电宝自启

串口调试：在 REPL 中执行 import main 后调用 main.run()，观察日志与按键响应。
接充电宝自动运行：在 main.py 最末尾保留 if __name__ == "__main__": 保护循环（捕获异常并短延时恢复），保存上传后拔掉电脑线、接充电宝上电即可自动启动。

4. 接线图（ESP32-C3 Super Mini）

                        +---------------------------------------+
                        |        ESP32-C3 Super Mini            |
                        +---------------------------------------+
   
  5V -------------------+--> MAX98357A VIN & SD卡模块 VCC 
  
  3.3V -----------------+--> 8针脚 ST7735 VCC & BLK 
  
  GND ------------------+--> 共地（全部模块 + 两颗按键另一端） 
  

  [1.8" ST7735 128x160 SPI TFT - 8 针脚] 
  
  1. VCC  --------------+--> 3.3V (ESP32-C3 Super Mini)
  
  2. GND  --------------+--> GND (ESP32-C3 Super Mini)
  
  3. SCL  --------------+--> GPIO 4 (SCK)
  
  4. SDA  --------------+--> GPIO 6 (MOSI)
  
  5. RES  --------------+--> GPIO 20 (通常标为 RX)
  
  6. DC   --------------+--> GPIO 3
  
  7. CS   --------------+--> GPIO 10
  
  8. BLK  --------------+--> 3.3V (ESP32-C3 Super Mini)

  [Micro SD 卡模块 - SPI] 
  
  SCK  ------------------+--> GPIO 4 (与屏幕共用)
  
  MOSI ------------------+--> GPIO 6 (与屏幕共用)
  
  MISO ------------------+--> GPIO 5
  
  CS   ------------------+--> GPIO 7
  

  [两颗实体按键 - 直连 ESP32-C3 Super Mini GPIO，按下接 GND]

  GPIO 21 (或空闲脚) ----+--> [按键A: 分类下一项，播报第1词] --> GND
  
  GPIO 8 (或空闲脚) -----+--> [按键B: 词条下一项，显示并播报] --> GND
  
  
  [MAX98357A I2S 功放]
  
  LRC (WS) --------------+--> GPIO 0
  
  BCLK ------------------+--> GPIO 1
  
  DIN  ------------------+--> GPIO 2
  
  MAX98357A 端子 --------+--> 4欧3W 喇叭正/负极

5. 设备列表（ESP32-C3 Super Mini 方案）

主控开发板：ESP32-C3 Super Mini（运行 MicroPython，负责词库读取、界面渲染、按键扫描与 I2S 音频输出）。

显示屏模块：1.8 英寸 128×160 ST7735 SPI TFT 彩屏（8 针脚，与 SD 卡共用 ESP32-C3 Super Mini 的 SPI(1) 总线）。

存储模块：Micro SD 卡模块及对应 SD 卡（存放词库目录与 .wav 语音文件，挂接在 ESP32-C3 Super Mini 的 SPI(1) 总线上）。

音频功放模块：MAX98357A I2S 数字功放模块（接收 ESP32-C3 Super Mini 的 I2S 信号并驱动喇叭）。

扬声器：4 欧 3W 喇叭（连接至 MAX98357A 输出端子）。

控制输入：实体轻触按键 × 2（分别接 ESP32-C3 Super Mini 的按键 GPIO 与 GND，用于切换分类/词条及重播等操作）。

供电设备：USB 5V 电源或便携充电宝（为 ESP32-C3 Super Mini 及外设提供供电，注意共地与电源稳定性）。





https://github.com/user-attachments/assets/e5b9b1ea-945e-4c79-b539-3d713b5ec817










https://youtu.be/wth5hhqZO4M


























