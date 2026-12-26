# encoding: UTF-8
# Native SketchUp example. Use only with the approved run.py launcher:
# no templates, original user documents or third-party plug-ins are modified.
model = Sketchup.active_model
raise 'Use a dedicated job copy' unless File.basename(model.path).match?(/\A_seed-[0-9a-f]{32}\.skp\z/) &&
  File.identical?(File.dirname(model.path), STUDIO_DIR)
file = File.join(STUDIO_DIR, 'design.skp')
preview = File.join(STUDIO_DIR, 'preview.png')
raise 'Output already exists' if File.exist?(file) || File.exist?(preview)
parts = JSON.parse(<<~'BOXES')
{"units":"mm","boxes":[
  {"name":"FL-01 展台地坪","origin":[0,0,0],"size":[6000,4000,120],"color":"#EFE9DC"},
  {"name":"WL-01 海松绿背墙","origin":[0,3900,120],"size":[6000,100,3000],"color":"#1A4850"},
  {"name":"WL-02 侧墙","origin":[0,1200,120],"size":[100,2700,3000],"color":"#EFE9DC"},
  {"name":"ID-01 悬浮信息牌","origin":[2280,3830,1390],"size":[2900,70,1200],"color":"#EFE9DC"},
  {"name":"ID-02 品牌色块","origin":[2490,3780,1610],"size":[350,50,760],"color":"#E4724D"},
  {"name":"ID-03 信息线一","origin":[3090,3790,2000],"size":[1650,40,95],"color":"#252C34"},
  {"name":"ID-04 信息线二","origin":[3090,3790,1790],"size":[1040,40,45],"color":"#1A4850"},
  {"name":"FN-01 白蜡木格栅","origin":[240,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-02 白蜡木格栅","origin":[435,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-03 白蜡木格栅","origin":[630,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-04 白蜡木格栅","origin":[825,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-05 白蜡木格栅","origin":[1020,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-06 白蜡木格栅","origin":[1215,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-07 白蜡木格栅","origin":[1410,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-08 白蜡木格栅","origin":[1605,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"FN-09 白蜡木格栅","origin":[1800,3670,120],"size":[65,230,3000],"color":"#D89959"},
  {"name":"JN-01 接待台踢脚","origin":[700,700,120],"size":[1450,550,100],"color":"#252C34"},
  {"name":"JN-02 接待台","origin":[665,665,220],"size":[1520,620,880],"color":"#D89959"},
  {"name":"JN-03 接待台面","origin":[620,620,1100],"size":[1610,710,60],"color":"#1A4850"},
  {"name":"PD-01 陈列台","origin":[3380,1880,120],"size":[600,600,580],"color":"#1A4850"},
  {"name":"LT-01 灯箱","origin":[3380,1880,700],"size":[600,600,45],"color":"#EFE9DC"},
  {"name":"OB-01 展品占位","origin":[3545,2045,745],"size":[270,270,430],"color":"#E4724D"},
  {"name":"PD-02 陈列台","origin":[4135,1660,120],"size":[600,600,760],"color":"#1A4850"},
  {"name":"LT-02 灯箱","origin":[4135,1660,880],"size":[600,600,45],"color":"#EFE9DC"},
  {"name":"OB-02 展品占位","origin":[4300,1825,925],"size":[270,270,365],"color":"#E4724D"},
  {"name":"PD-03 陈列台","origin":[4890,1440,120],"size":[600,600,940],"color":"#1A4850"},
  {"name":"LT-03 灯箱","origin":[4890,1440,1060],"size":[600,600,45],"color":"#EFE9DC"},
  {"name":"OB-03 展品占位","origin":[5055,1605,1105],"size":[270,270,300],"color":"#E4724D"}
]}
BOXES
model.start_operation('Studio | Modular exhibition stand', true)
begin
  # Clear only the fresh copy of SketchUp's Simple template, including its stock person.
  model.entities.clear!
  model.options['UnitsOptions']['LengthFormat'] = 0
  model.options['UnitsOptions']['LengthUnit'] = 2
  model.options['UnitsOptions']['LengthPrecision'] = 0
  finishes = {}
  components = {}
  parts.fetch('boxes').each do |box|
    xyz = box.fetch('origin').map(&:mm)
    dx, dy, dz = box.fetch('size').map(&:mm)
    name = box.fetch('name')
    hex = box.fetch('color')
    material = finishes[hex] ||= begin
      swatch = model.materials.add("Studio #{hex}")
      swatch.color = Sketchup::Color.new(*hex[1..].scan(/../).map(&:hex))
      swatch
    end
    key = [dx, dy, dz, hex]
    definition = components[key] ||= begin
      part = model.definitions.add(name)
      face = part.entities.add_face([0,0,0], [dx,0,0], [dx,dy,0], [0,dy,0])
      face.reverse! if face.normal.z < 0
      face.pushpull(dz)
      part
    end
    instance = model.entities.add_instance(definition, Geom::Transformation.translation(xyz))
    instance.name = name
    instance.layer = model.layers.add("Studio-#{name.split('-').first}")
    instance.material = material
  end
  view = model.active_view
  view.camera = Sketchup::Camera.new([10_200.mm,-7_900.mm,7_800.mm], [3_000.mm,2_000.mm,1_550.mm], Z_AXIS)
  view.zoom_extents
  view.zoom(0.90)
  model.pages.add('01 | Exhibition stand')
  model.commit_operation
rescue StandardError
  model.abort_operation
  raise
end
raise 'Model save failed' unless model.save(file) && File.size?(file)
view.refresh
raise 'Preview export failed' unless view.write_image(filename: preview, width: 960, height: 640, antialias: true)
