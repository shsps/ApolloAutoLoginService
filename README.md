# How to set environment

## Download BlueStack as mobile simulator

## Setting BlueStack config
顯示 → 直向 1080 X 1920 (U can use other resolusion, but u need to get button point by yourself)
進階 → Android調適橋 (ADB) → 開啟

## Get a adb.exe and add adb.exe to your environment variable

## Test adb is useable
Excute -> adb devices
My emulator is always named emulator-5554. If yours uses a different name, please update the serial field in config.json

## Install python package
1. python -m venv .venv
2. .\.venv\Scripts\Activate.ps1
3. pip install -r requirements.txt

## Test whether this project can run
python ./mian.py 