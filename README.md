# Wolf-x-Shake
一个非常神奇的软件，用来连接郊狼和地震(?)

Wolf x shake 在一个窗口里显示 SeedLink 波形和郊狼 3.0 官方 App 上报的 A/B 通道强度与上限。两者独立运行，工具只读，不发送刺激控制指令。停止波形或断开连接不会让设备归零。

![浅蓝粉色界面，显示合成波形与示例网络地址](preview.png)

## Windows 快速开始

安装 Python 3.12，在项目目录打开终端，依次运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Start.cmd
```

之后可直接双击 Start.cmd。启动时使用合成信号，默认不开启局域网监听。

- **波形**　填写 SeedLink 地址、台网、台站和通道，点击「连接 SeedLink」。相对幅度由最近两秒的去均值 RMS 与满格值计算，仅用于显示。
- **手机配对**　在可信局域网选择与手机同网段的电脑地址，点击「生成配对二维码」，用官方 App 的 SOCKET 控制扫码。详情见[使用说明](使用说明.txt)。
- **隐私**　配对使用明文 WebSocket，端口为 TCP 9999。请勿向公网开放端口。分享截图前遮挡真实网络地址、台站信息和配对二维码。

已在 Windows 上测试演示界面和模拟手机配对、回读及重连。真实台站和郊狼真机兼容性尚未验证。
