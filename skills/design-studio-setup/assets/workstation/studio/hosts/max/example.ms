-- Gallery pavilion / editable native primitives. Run inside an empty studio scene.
(
    if objects.count != 0 do throw "Expected an empty studio scene."
    local pathMax = pathConfig.convertPathToAbsolute (substituteString (STUDIO_DIR + "/pavilion.max") "/" "\\")
    local previewPath = substituteString (STUDIO_DIR + "/preview.png") "/" "\\"
    local reportPath = STUDIO_DIR + "/host.txt"
    for f in #(pathMax,previewPath,reportPath) where doesFileExist f do throw ("Refusing existing output: " + f)
    local report = createFile reportPath encoding:#utf8
    format "Max: %\n" (maxVersion()) to:report
    for r in rendererClass.classes where (matchPattern (r as string) pattern:"*ray*" ignoreCase:true or matchPattern (r as string) pattern:"*corona*" ignoreCase:true) do
        format "Registered: %\n" r to:report
    flush report
    local mm = units.decodeValue "1mm"
    local clay = standardMaterial name:"Brick | Clay" diffuse:(color 170 62 34)
    local stone = standardMaterial name:"Stone | Limestone" diffuse:(color 220 198 160)
    local blue = standardMaterial name:"Metal | Petrol" diffuse:(color 17 63 72)
    local gold = standardMaterial name:"Satin | Brass" diffuse:(color 230 145 36) specularLevel:40 glossiness:26
    fn studioBox label dims loc mat scaleMM =
    (
        local n = box name:label width:(dims.x*scaleMM) length:(dims.y*scaleMM) height:(dims.z*scaleMM) pos:(loc*scaleMM)
        n.material = mat
        n.wireColor = mat.diffuse
        n
    )
    studioBox "SITE_Base" [6500,4100,140] [0,0,-140] blue mm
    studioBox "SITE_Floor" [6400,4000,45] [0,0,0] stone mm
    studioBox "WALL_Back" [6400,120,2900] [0,1940,45] clay mm
    studioBox "WALL_West" [120,3800,2900] [-3140,-20,45] clay mm
    for i=0 to 11 do studioBox ("SCREEN_Fin_" + (i as string)) [80,190,2700] [(-2750+i*160),1690,45] stone mm
    for i=0 to 6 do studioBox ("CANOPY_Rail_" + (i as string)) [120,3400,120] [(-2890+i*370),150,2780] blue mm
    studioBox "CANOPY_Beam" [2720,130,160] [-1840,-1450,2630] blue mm
    for x in #(-2950,-730) do studioBox (uniqueName "CANOPY_Post_") [125,125,2585] [x,-1450,45] blue mm
    local plinth = cylinder name:"ART_Plinth" radius:(580*mm) height:(680*mm) sides:64 pos:([1070,-180,45]*mm) material:blue
    local halo = torus name:"ART_Halo" radius1:(710*mm) radius2:(94*mm) segments:80 sides:24 pos:([1070,-180,1529]*mm) material:gold
    rotate halo (angleaxis 90 [1,0,0])
    local jewel = sphere name:"ART_Core" radius:(255*mm) segs:48 pos:([1070,-180,1529]*mm) material:clay
    local cameraA = targetCamera name:"CAM_Overview" pos:([7400,-11500,6000]*mm) target:(targetObject name:"AIM_Overview" pos:([0,0,1200]*mm)) fov:41
    local key = omniLight name:"KEY_Warm" pos:([2300,-3400,6500]*mm) multiplier:1.15
    local fill = omniLight name:"FILL_Left" pos:([-1900,-2200,2800]*mm) multiplier:0.45
    renderers.current = Default_Scanline_Renderer()
    backgroundColor = color 28 35 50
    renderWidth = 640
    renderHeight = 400
    local countBefore = objects.count
    local saved = saveMaxFile pathMax quiet:true useNewFile:false
    format "Save returned: %; file exists: %\n" saved (doesFileExist pathMax) to:report
    flush report
    if not (doesFileExist pathMax) do throw "Native save failed."
    if not (loadMaxFile pathMax quiet:true allowPrompts:false) do throw "Native reload failed."
    if objects.count != countBefore or getNodeByName "ART_Halo" == undefined do throw "Scene verification failed."
    format "Saved and reloaded: % nodes; units per mm: %\n" objects.count mm to:report
    format "Preview renderer: %\n" (classOf renderers.current) to:report
    close report
    local frame = render camera:(getNodeByName "CAM_Overview") outputwidth:640 outputheight:400 vfb:false outputfile:previewPath
    if frame == undefined or not (doesFileExist previewPath) do throw "Preview missing."
    close frame
)
