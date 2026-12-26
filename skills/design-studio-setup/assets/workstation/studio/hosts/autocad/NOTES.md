# AutoCAD Core Console

使用本机 accoreconsole.exe，不连接桌面的 acad.exe。需可信公制 acadiso.dwt，见 studio/apps.json 的 autocad 和 autocad_template。复制模板后由独立控制台按毫米绘制，另一次独立打开 DWG 核验句柄、图层、实体类型、几何和单位。只允许受限 JSON，不接收原始命令、路径和任意 AutoLISP。每个作业生成独立 plan.dwg、preview.svg、draw.log、reopen.log，另有模板备份和生成的 .scr。SVG 仅为几何示意。缺少安装、许可或脚本受到管理策略限制时停止，由用户处理。勿关闭安全策略。

字段见 example.json。1–2000 项，单位 mm；图层大写字母开头，前缀自动加 DS_。rect 后四项为左下及右上点，line 为起止点，circle 为圆心和半径。使用 WCS 的 XY 平面。范围限制为各坐标绝对值不超过 10 km。仅面向新建二维 DWG。
