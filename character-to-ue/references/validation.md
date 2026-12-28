# 技术检查与交付

## Blender 预检

在副本上操作。检查场景单位、实测身高、面朝方向、地线、原点和参考姿势。不要在已经绑定的角色上盲目应用缩放。将程序材质转成目标支持的贴图或重建材质，检查贴图是否使用可迁移路径。

在 PowerShell 中将 $blender、$blend 和 $skill 分别指向 Blender 可执行文件、源场景和本 Skill 根目录。输出父目录需存在，文件名需未被占用。

```powershell
& $blender -b $blend --python-exit-code 1 -P "$skill/scripts/blender_audit.py" -- --out "$PWD/model-check.json"
```

多角色场景可追加 `--rig 骨架对象名`。只有目标明确了单顶点影响上限时才传 `--max-influences 4` 等参数。脚本读取当前场景基础网格、变形组和文件内动作。未指定骨架时也列出静态网格。报告中的未使用骨按整套骨架汇总，结合蒙皮方式和刚性附件人工判断。基础三角数不含修改器与导出分裂，动作清单不代表每个动作都属于当前骨架。检查器不会保存场景。

## 试导与批量迁移

1. 根据目标版本选用原生工程或适用的交换格式。FBX 管线先导一套网格、目标变形骨和必要的父级。一条动作仅导出所需轨道，固定采样率、范围、坐标和缩放。避免额外根节点、无意导出所有动作及重复添加末端骨。需要面部时单独确认形态键、曲线和法线传递。
2. 新建测试目录，确认导入后的骨数、层级、参考姿势、角色高度、前向、鞋底、法线和材质槽。对照源文件的静止帧、运动极值和结束帧。导入器报告重建绑定姿势时检查肩、指、脚和布料相对位置，不能仅根据导入成功判断。
3. 首条动作过关后复用同样参数导入其余动作，检查重定向、压缩误差、循环、根位移、碰撞体、挂点和事件。在实际镜头检查视锥裁剪，定向扩大确实越界的附件包围盒。性能要求明确时在目标设备记录 LOD、材质开销和帧耗时。

## UE 回读

脚本使用 UE 编辑器 Python 接口，在 UE 5.5.4 验证过。需要可用的 PythonScriptPlugin 和 EditorScriptingUtilities。先在已有测试项目副本上运行，不修改用户的插件配置。将下面示例中的对象、骨名、帧率换成当前工程值。$editor 指向 UnrealEditor-Cmd.exe，$project 指向 .uproject。对不同采样率分批执行。使用未占用的报告路径。

```powershell
$env:CHARACTER_AUDIT_CONFIG = "$PWD/character-audit.json"
$config = @{
  mesh = '/Game/Helion/Character/SK_Helion'
  bones = @('pelvis','hand_r','cape_05')
  fps = 30
  clips = @('/Game/Helion/Motion/A_Helion_Mach')
  out = "$PWD/ue-check.json"
}
if ((Test-Path $env:CHARACTER_AUDIT_CONFIG) -or (Test-Path $config.out)) { throw '请选择新的配置和报告路径' }
$config | ConvertTo-Json | Set-Content -Encoding utf8 $env:CHARACTER_AUDIT_CONFIG
& $editor $project -run=pythonscript "-script=$skill/scripts/ue_audit.py" -unattended -nop4 -nullrhi -stdout "-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities"
```

确认日志包含 CHARACTER_AUDIT_WRITTEN 且新报告存在。脚本针对与网格共享同一 Skeleton 的 AnimSequence。重定向前的源序列需用对应源网格检查。报告检查空材质槽、骨名、时长、位置有限性以及每轴最大值减最小值和首尾距离，单位厘米。包含结束样本。结果只反映动画姿势空间，不含关卡 Actor 移动、实时布料、镜头与特效。旋转、视觉穿插和运行逻辑需另查。

## 发布前

- 在能渲染的环境里重新打开交付副本。实际运行地图或播放动作，记录引擎版本、关键帧和可复现的检查结果。无渲染模式只能证明数据可读取。若要求可操控，还要验证输入、移动、状态切换、受击、挥空与打断。
- 按需交付可编辑源、目标工程、贴图、独立动作和动作表、预览、运行说明及来源记录。动作表注明帧率、零基或一基、循环、命中窗口和根运动。移除临时缓存，保留工程依赖，压缩后校验并抽查解压副本。
- 不用“电影级”代替证据。用同机位前后对比、脸部特写、极限姿势、完整动作和实机画面说明达成了什么。静帧、动作库、预设演出和可玩角色分开说明。
## 表面预检与抽样

在可信场景或隔离测试文件中执行。设置 $report 为尚不存在的 JSON 路径。按需用 --prefix 指定同一 LOD 的对象名前缀，用 --limit 指定这组选中对象的总三角面上限。两个参数均可省略。不要将所有 LOD 同时算作实机预算。

    & $blender -b $blend --disable-autoexec --python-exit-code 1 -P "$skill/scripts/surface_audit.py" -- --out $report --prefix CHR_

检查当前视图层，含隐藏网格。evaluated_triangles 取当前帧修改器求值结果，禁用自动执行可能影响驱动器；单独核对实例、毛发、导出和引擎统计。其余几何与活动 UV 检查使用基础网格。边界与孤边分列，按资产用途判断。仅报告，不焊点、不重算法线、不覆盖已有报告。

- stretch_faces 是局部最大与最小拉伸之比超过 --stretch 的面，默认 3 仅作筛查。假定方形贴图，非方图按实际像素复核。collapsed_faces 是 UV 面积退化，invalid_faces 含无效坐标或退化几何。另用棋盘格与已知单位检查绝对密度。
- overlap_pairs 统计同一对象中有效 UV 三角形正面积相交，示例为零基面号。接边不算；共享 UV 的镜像和不同材质可能有意重合。complete 为 false 时结果只是下限，分组检查或增大 --pairs。跨对象同图集、其他通道和微小交叠另查。空 UV 不能视为通过。
- file_images 覆盖全文件，按文件名独立词提示数据贴图与颜色贴图混用，复核节点实际用途。只报告总位数和通道数，不推断原文件单通道位深。序列、UDIM、已打包和生成图的外部文件缺失状态需另判。脚本返回成功只代表生成了报告。
- 先跑已有 blender_audit.py，再交叉查看表面报告。导出前不做无差别按距离合并。检查独立衣片、眼睑、口腔、形态键与蒙皮，必要修复在可恢复副本上做。按 evidence.md 记录复测结果。
