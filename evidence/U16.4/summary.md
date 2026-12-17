# U16.4 · 图表系统与跨国比较 — READY FOR REVIEW

## 改在哪里
六类图表统一呈现：横向图例置底、底边距 40→76、autosize、共用高度 420（热力图按行缩放），经 theme.layout_update 注入；十国封闭配色/纹理、焦点 2.5+直接标注、单轴禁双轴、缺失≠零、三种连线（巴西 0/0/4）与原始数据/导出逐字节不变。新增纯模块 chart_spec.py（SeriesSpec 元数据供日历/相邻规则、validate_unit 拒绝混单位、traces_from_spec 与宏观装配器逐字节一致、纯格式化），用内存 TSTX 第二序列经现有 line_chart 验证复用。比较页空交集时显醒目主按钮“Select {n} covered: {names}”一键选中覆盖国（on_click 回调），部分覆盖时字幕点名未覆盖国并保留选择，绝不静默替换；柱状默认共同日期、混合最新需显式勾选并带每柱日期、年均仅限 12/12 月。

## 如何验收
巴西切换三种连线（0/0/4 桥）；选不覆盖国家试恢复按钮一键选中；比较年度柱状图与共同日期柱状图；十国图例仅一条加粗焦点+直接标注。

## 测试与成本
聚焦 288 通过；全量 pytest 2462 通过（2432+30 新，1 既有警告，186.92s）exit 0；ruff 6 文件洁净；CLI ok/database；staging 浏览器 22 会话/201 步 PASS（sentinel staging-local·16065·b7e3f1a9c2d4，零截图）、local 21/198 PASS。一次 staging 失败因 Streamlit 缓存旧模块（图例 null），按 OpsRunbook 重启两进程修复，未降低任何断言；零付费调用。

## Git 与恢复
分支 innovationlab-upgrade；提交“U16.4: Chart System and Comparison”；标签 macropulse/r20261215a/U16.4；回滚目标 2be1493（U16.3）。远端验证待推送后确认（pending）。

## 限制与下一步
仅本地+隔离 staging 验证；云端只读探针待推送后执行；不改 S03 schema/API/briefing 边界与生产库。按夜间批次指令技术验证后自动进入 U16.5（一键研究案例）。

验收通过，执行下一编号
退回当前编号，修改……
