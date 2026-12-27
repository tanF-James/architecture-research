# 医院流线分析（Hospital Circulation）

**从入口追到哪里，才有依据画出一条线？** [纳尔逊·曼德拉儿童医院（Nelson Mandela Children’s Hospital）][mandela]的设计说明可定位院内交汇点的数量和组织方式。[山东大学齐鲁医院急诊综合楼（Qilu Hospital of Shandong University Emergency Medical Building）][qilu]则交代了两侧道路分别接入哪种车流。两案的文字都不足以画出医护与患者各自的全程路线。

## 四类路径分别能确认什么

| 路径 | 曼德拉儿童医院 | 齐鲁医院急诊综合楼 |
| --- | --- | --- |
| 医护（Staff） | 上层病房与较低楼层的重症监护区分层布置。医护从哪里换层、哪些通道限工作人员使用，原文未说明。 | 医梯联系护理单元、医技和急诊。还需院方的电梯使用规则，才能判断医护和患者能否同乘。 |
| 患者（Patients） | 中央街道连接六个专科翼，设三处主要交汇点。分层意在减少交叉、帮助辨向，患者从入口到具体诊室的转向点待查。 | 较低的趵突泉南路侧设出租车落客区，接驳区与「城市客厅」平层相接。由此到分诊、候诊是否与担架转运交叉，仍待核对。 |
| 救护车（Ambulances） | 未见车辆进场侧、停靠点或转运入口的文字说明。 | 较高的文化西路侧设急救广场，[有方（Archiposition）报道][yf]明确提到急救专用入口。停车后在哪里交接担架、如何抵达抢救室仍待查。 |
| 疏散（Evacuation） | 缺少从病区经哪些出口到达室外的连续记录。 | 两处日常到达面与疏散出口的对应关系未获证实。 |

**回查原文。** [曼德拉案][mandela]搜 `three main junctions`，再读图集前含 `critical care` 的段落。[齐鲁案][qilu]查 `Functionality` 的救护车与电梯说明、`Circulation` 的双首层（Double F1）与平层接驳说明。对照[有方中文稿][yf]的「救治与效率」「秩序与融合」两节。两篇 ArchDaily 文章均标明由建筑师供稿，有方注明孟建民团队授权。齐鲁两文按同一组设计陈述使用，现行通行安排仍需向院方核实。

## 打开图件后先查什么

下列序号为 ArchDaily 图集位置，编号对应[筑迹图件索引](../../studio/publications.json)。本次只核对原文、图页入口或图注，未下载、判读图像。表中均为待读图问题。

| 案例与图件 | 核查问题 |
| --- | --- |
| 曼德拉 [19 · 地面层平面（Ground Floor Plan）][m19] · `27ba8e7daf995ee1` | 能否从患者入口沿中央街道逐一标出交汇点？哪些需要换层才能找到？ |
| 曼德拉 [20 · 上层平面（1st Floor Plan）][m20] · `26831bed1d1f2dea` | 对齐两层楼梯和电梯后，哪里有明确的医护专用标记？ |
| 曼德拉 [23 · 剖面（Section）][m23] · `153bf974ab81c11e` | 这道剖切线经过哪些功能区，能与哪处楼梯或电梯对上？ |
| 齐鲁 [13 · 总平面（Site Plan）][q13] · `d4fc8aa13fd8a528` | 两条路的车行出入口在哪里？步行者到门前要不要横穿车道？ |
| 齐鲁 [15 · 一层平面（1F Plan）][q15] · `0a1c6d27b0e18972` | 这一层对接哪一侧道路？急救入口、抢救室与医梯之间是否经过候诊通道？ |
| 齐鲁 [有方「港湾式落客接驳区」实景][yf] · `c48c4e578dbef56b` | 对照「秩序与融合」首段下方照片，路缘至门厅的步行段和车辆驶离方向能否同时辨认？ |

## 下一步与跨项目复用

先在图上分色标记有依据的路段，在无法确认的门、梯或交接点处停笔，记下所缺资料。两案的疏散问题另查对应楼层的消防疏散图与院方转运预案，专门核对行动受限患者的转移安排。现有材料不支持疏散合规判断。

**转到宾馆「落客前庭与大堂」。** 在同一张总图上，从落客点分别追踪驶离车辆和下车旅客，再从街道步行入口追到大堂。两股步行人流在哪里汇合，汇合前后各要横穿几次车道？用入口照片复核第一个交点能否看清来车。

**站点接入。** [ArchDaily 医院标签页][tag]可打开，混有兽医院等条目。限定站点检索可找到两案，结论只取自项目正文。[齐鲁剖面单页][qsection]本次未能打开，可回到有方文末「设计图纸」查找剖面图。[工作台默认检索](../../studio/publishers.py)在未配置外部搜索密钥时用本地索引匹配有方文章。本次能打开有方原文，仅说明这条已知链接可读。六件均有预览地址，图片能否实时加载尚未验证。

[mandela]: https://www.archdaily.com/870774/nelson-mandela-childrens-hospital-sheppard-robson-plus-john-cooper-architecture-plus-gapp-plus-ruben
[qilu]: https://www.archdaily.com/1003042/qilu-hospital-of-shandong-university-emergency-medical-building-meng-achitects
[yf]: https://www.archiposition.com/items/20230619053454
[m19]: https://www.archdaily.com/870774/nelson-mandela-childrens-hospital-sheppard-robson-plus-john-cooper-architecture-plus-gapp-plus-ruben/591043e3e58ece65420003ba-nelson-mandela-childrens-hospital-sheppard-robson-plus-john-cooper-architecture-plus-gapp-plus-ruben-ground-floor-plan
[m20]: https://www.archdaily.com/870774/nelson-mandela-childrens-hospital-sheppard-robson-plus-john-cooper-architecture-plus-gapp-plus-ruben/5910437ae58ece65420003b6-nelson-mandela-childrens-hospital-sheppard-robson-plus-john-cooper-architecture-plus-gapp-plus-ruben-1st-floor-plan
[m23]: https://www.archdaily.com/870774/nelson-mandela-childrens-hospital-sheppard-robson-plus-john-cooper-architecture-plus-gapp-plus-ruben/591043cfe58ece65420003b9-nelson-mandela-childrens-hospital-sheppard-robson-plus-john-cooper-architecture-plus-gapp-plus-ruben-section
[q13]: https://www.archdaily.com/1003042/qilu-hospital-of-shandong-university-emergency-medical-building-meng-achitects/649ab8325921181f4d8c9e35-qilu-hospital-of-shandong-university-emergency-medical-building-meng-achitects-site-plan
[q15]: https://www.archdaily.com/1003042/qilu-hospital-of-shandong-university-emergency-medical-building-meng-achitects/649ab8325921181fe08c9e35-qilu-hospital-of-shandong-university-emergency-medical-building-meng-achitects-1f-plan
[qsection]: https://www.archdaily.com/1003042/qilu-hospital-of-shandong-university-emergency-medical-building-meng-achitects/649ab832cb9c4651eea71e56-qilu-hospital-of-shandong-university-emergency-medical-building-meng-achitects-section
[tag]: https://www.archdaily.com/tag/hospital
