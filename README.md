# How to set environment

## Download LDPlayer as mobile simulator

## Setting LDPlayer config
LDPlayer → 軟體設定 → 顯示 → 解析度設定 → 手機板 1080 X 1920 (U can use other resolusion, but u need to get button point by yourself)
LDPlayer → 軟體設定 → 其他 → ADB 偵錯 → 開啟本機連接

## Add adb.exe to your environment variable

## Test adb is useable
Excute -> adb devices
My emulator is always named emulator-5554. If yours uses a different name, please update the serial field in config.json

## Excute InstallAKP.bat in ApolloAutoLoginService\ADBKeyBoard-2.4-dev\ADBKeyBoard-2.4-dev\InstallAPK.bat

## Install python package
pip install cryptography
pip install taiwan-holidays

## Change sample file name
account.sample.json -> account.json
encrypt_utils.sample.py -> encrypt_utils.py

## Test whether this project can run
python ./mian.py 