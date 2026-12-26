// Studio | ORBIT • AE 2024 | Run via File > Scripts > Run Script File.
// Standalone: no installer, networking, external script, or preferences changes.
(function () {
    var groupActive = false;
    try {
        if (!/^24\./.test(app.version)) throw new Error("请使用 After Effects 2024。");
        var project = app.project;
        if (!project || project.file || project.numItems !== 0 || project.dirty !== false) {
            throw new Error("已停止：只允许全新、未保存且未修改的空白工程。请先自行保存现有工作，再新建空白工程。");
        }
        var scriptFile = new File($.fileName);
        var hostDir = scriptFile.parent;
        var pluginRoot = hostDir.parent.parent.parent;
        if (hostDir.name !== "ae" || hostDir.parent.name !== "hosts" ||
            hostDir.parent.parent.name !== "studio" || !scriptFile.exists) {
            throw new Error("请直接运行插件目录 studio/hosts/ae 中的原文件，不要移动或复制到其他位置。");
        }
        var outputBase = new Folder(pluginRoot.fsName + "/work/ae");
        if (!outputBase.exists || outputBase.alias) {
            throw new Error("未找到原工作站的 work/ae 目录，或它是别名。未改动工程。");
        }
        var nonce = String((new Date()).getTime()) + "-" + String(Math.floor(Math.random() * 1000000000));
        var dir = new Folder(outputBase.fsName + "/manual-orbit-" + nonce);
        if (dir.exists || (new File(dir.fsName)).exists || !dir.create() || !dir.exists || dir.alias) {
            throw new Error("无法创建独立作业目录，或目录已存在；已停止，不会覆盖。请检查工作盘与 AE 的文件写入权限。");
        }
        var STUDIO_DIR = dir.fsName.replace(/\\/g, "/");
        var out = new File(STUDIO_DIR + "/project.aep");
        var preview = new File(STUDIO_DIR + "/preview.png");
        if (out.exists || preview.exists || dir.getFiles().length !== 0)
            throw new Error("作业目录非空；不会覆盖文件。");
        app.beginUndoGroup("Studio / ORBIT");
        groupActive = true;
        (function () {
            var c = app.project.items.addComp("ORBIT / Motion identity", 960, 540, 1, 4, 25);
            var ink = [0.0667, 0.098, 0.184], paper = [0.973, 0.961, 0.93];
            var orange = [0.996, 0.361, 0.18], iris = [0.212, 0.294, 0.88];
            var T = "ADBE Transform Group", P = "ADBE Position", O = "ADBE Opacity";
            function at(l, x, y) { l.property(T).property(P).setValue([x, y]); }
            function shape(name, x, y, w, h, color, ellipse, stroke) {
                var layer = c.layers.addShape();
                layer.name = name;
                var v = layer.property("ADBE Root Vectors Group");
                var item = v.addProperty(ellipse ? "ADBE Vector Shape - Ellipse" : "ADBE Vector Shape - Rect");
                item.property(ellipse ? "ADBE Vector Ellipse Size" : "ADBE Vector Rect Size").setValue([w, h]);
                if (stroke) {
                    var s = v.addProperty("ADBE Vector Graphic - Stroke");
                    s.property("ADBE Vector Stroke Color").setValue(color);
                    s.property("ADBE Vector Stroke Width").setValue(stroke);
                } else {
                    v.addProperty("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color").setValue(color);
                }
                at(layer, x, y);
                return layer;
            }
            function label(name, text, x, y, size, color, bold) {
                var l = c.layers.addText(text); l.name = name;
                var source = l.property("ADBE Text Properties").property("ADBE Text Document");
                var d = source.value;
                d.font = bold ? "Arial-BoldMT" : "ArialMT";
                d.fontSize = size; d.fillColor = color; d.applyFill = true;
                d.justification = ParagraphJustification.LEFT_JUSTIFY; d.tracking = bold ? -35 : 100;
                source.setValue(d);
                at(l, x, y);
                return l;
            }
            function reveal(l, start, x, y) {
                var op = l.property(T).property(O), pos = l.property(T).property(P);
                op.setValueAtTime(start, 0); op.setValueAtTime(start + 0.48, 100);
                pos.setValueAtTime(start,[x, y+22]); pos.setValueAtTime(start+0.24,[x,y+4]);
                pos.setValueAtTime(start+0.48,[x,y]);
            }
            shape("Paper",480,270,960,540,paper,false,0);
            shape("Masthead / rule",480,75,832,1.5,ink,false,0);
            shape("Footer / rule",480,465,832,1.5,ink,false,0);
            shape("Edition indicator",70,48,12,12,orange,true,0);
            label("Collection","MOTION STUDIES",90,53,13,ink,false);
            label("Edition","01  /  04",827,53,13,ink,false);
            label("Index","FORM   +   TIME",64,496,12,ink,false);
            label("Frame rate","25 FPS",840,496,12,ink,false);
            shape("Orbit / track",716,270,298,298,ink,true,2);
            shape("Orbit / core",716,270,196,196,iris,true,0);
            shape("Orbit / negative",754,249,96,96,paper,true,0);
            var dot = shape("Orbit / satellite",716,270,55,55,orange,true,0);
            dot.property(T).property("ADBE Anchor Point").setValue([-149, 0]);
            var angle = dot.property(T).property("ADBE Rotate Z");
            angle.setValueAtTime(0, -144); angle.setValueAtTime(4, 216);
            reveal(label("Title","ORBIT",58,300,139,ink,true),0.05,58,300);
            reveal(label("Subtitle","A STUDY IN ROTATION",66,347,16,iris,false),0.24,66,347);
            c.time = 1.2;
            try { c.saveFrameToPng(c.time, new File(STUDIO_DIR + "/preview.png")); } catch (optionalPreview) {}
        }());
        app.endUndoGroup();
        groupActive = false;
        if (project.file || out.exists || project.numItems < 1)
            throw new Error("工程保存条件不满足。未覆盖已有文件。");
        project.save(out);
        if (!out.exists || out.length < 128)
            throw new Error("未确认工程保存，请检查工作盘与当前权限。");
        alert("ORBIT 工程已保存：\n" + out.fsName + "\n\n" +
              (preview.exists ? "预览：" + preview.fsName : "工程已保存，未检测到可选预览。"));
    } catch (e) {
        if (groupActive) try { app.endUndoGroup(); } catch (ignored) {}
        alert("Studio / ORBIT\n" + String(e) + "\n行号：" + e.line);
    }
}());
