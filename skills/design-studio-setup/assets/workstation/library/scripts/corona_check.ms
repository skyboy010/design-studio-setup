(
 if objects.count != 0 do throw "A new scene is required."
 local dst = substituteString STUDIO_DIR "/" "\\"
 local label = "corona"
 local report = createFile (dst + "\\renderer.txt") encoding:#utf8
 local eng = CoronaRenderer()
 renderers.current = eng
 format "Assigned: %\n" (classOf renderers.current) to:report
 for prop in (getPropNames eng) where matchpattern (prop as string) pattern:"*limit*" ignoreCase:true do format "%=%\n" prop (getProperty eng prop) to:report
 flush report
 fn setOpt x key v = (if isProperty x key do setProperty x key v)
 if not (isProperty eng #progressive_passLimit) do throw "Missing pass limit"
 eng.progressive_passLimit=3
 setOpt eng #denoise_mode 0
 local mm = units.decodeValue "1mm"
 local ground = CoronaPhysicalMtl()
 local paint = CoronaPhysicalMtl()
 local gold = CoronaPhysicalMtl()
 fn pigment mat c = (
  if isProperty mat #basecolor then mat.basecolor=c else if isProperty mat #diffuse then mat.diffuse=c else throw "No compatible material color"
 )
 pigment ground (color 159 172 180)
 pigment paint (color 21 90 98)
 pigment gold (color 240 126 59)
 local base = box name:"Ground" length:(11000*mm) width:(11000*mm) height:(50*mm) pos:[0,0,0] material:ground
 local disk = cylinder name:"Plinth" radius:(680*mm) height:(140*mm) sides:96 pos:([0,0,50]*mm) material:paint
 local orb = sphere name:"Ceramic" radius:(335*mm) segs:64 pos:([-165,45,525]*mm) material:gold
 local block = box name:"Sample" length:(300*mm) width:(300*mm) height:(380*mm) pos:([300,-75,190]*mm) material:paint
 local cam = targetCamera name:"Hero" pos:([1800,-3500,1900]*mm) target:(targetObject name:"Aim" pos:([0,0,420]*mm)) fov:31
 local key = CoronaLight name:"Key" pos:([-900,-700,2100]*mm)
 setOpt key #width (650*mm)
 setOpt key #height (550*mm)
 setOpt key #intensity 8.0
 local fill=omniLight name:"Fill" pos:([1300,-900,1800]*mm) multiplier:0.35
 backgroundColor = color 93 106 124
 renderWidth=320
 renderHeight=200
 format "Native material: %; light: %\n" (classOf paint) (classOf key) to:report
 flush report
 local out = dst + "\\" + label + ".max"
 if not (saveMaxFile out quiet:true) do throw "Cannot save .max"
 if not (loadMaxFile out quiet:true) do throw "Cannot reopen .max"
 local rendererName=(classOf renderers.current) as string
 if not (matchPattern rendererName pattern:("*"+ "Corona" +"*") ignoreCase:true) do throw "Renderer mismatch"
 format "Reloaded: %; nodes: %\n" rendererName objects.count to:report
 flush report
 local pic=render camera:(getNodeByName "Hero") outputwidth:320 outputheight:200 vfb:false outputfile:(dst+"\\preview.png")
 if pic==undefined or not (doesFileExist (dst+"\\preview.png")) do throw "No image"
 format "Rendered: %; % x %\n" (classOf renderers.current) pic.width pic.height to:report
 close pic
 close report
)