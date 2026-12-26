// Trusted sample. Build the project in memory; run.py commits project.aep after success.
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

STUDIO_VERIFY_ORBIT = true;
