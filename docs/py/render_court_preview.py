"""从成品 MDX800 和 BLP1 离屏复核星庭，省略游戏自带摆件和运行时单位。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def export():
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(root))
    from tools.vfx_studio.mdx_parser import parse_mdx_file
    from war3_art_lib import decode_blp1_to_rgba, find_blender
    folder = root/"map/resource/court"
    output = root/"docs/art/astral_court_render.png"
    with tempfile.TemporaryDirectory(prefix="court_render_") as work:
        temp = Path(work)
        geometry = []
        import struct
        from spire_court_art import TILE_PATH
        w3e = (root/"map/map/war3map.w3e").read_bytes()
        cells = w3e[-97*97*7:]
        verts,indices,uvs = [],[],[]
        # 包含门槛下方和台阶外侧的完整降坡，不能只渲染场内平面。
        for row in range(16,80):
            for col in range(16,80):
                k = cells[(row*97+col)*7+5]
                u,v = (4+k%4)/8,k//4/4
                n = len(verts)//3
                for x,y in [(0,0),(1,0),(1,1),(0,1)]:
                    z = struct.unpack_from("<H",cells,((row+y)*97+col+x)*7)[0]
                    layer = cells[((row+y)*97+col+x)*7+6] & 15
                    verts.extend([(col+x-48)*128,(row+y-48)*128,(z-8192)/4+(layer-2)*128])
                    uvs.extend([u+x/8,v+(1-y)/4])
                indices.extend([n,n+1,n+2,n,n+2,n+3])
        geometry.append(["Paving",verts,indices,uvs,0,0,0,1])
        def mount(model,i,offset):
            for g in parse_mdx_file(folder/(model+".mdx"))["geosets"]:
                geometry.append(["Ruins",g["verts"],g["indices"],g["uvs"],i,offset,0,1])
        mount("Compass",0,0)
        from spire_court_ruins import rotate,sector_origin,SECTORS
        for i,side in enumerate(["north","east","south","west"]):
            for model,x,y,scale in [("Orbit_"+side,1408,1408,1),("Orrery",0,2688,.24)]:
                dx,dy = rotate(x,y,i)
                for g in parse_mdx_file(folder/(model+".mdx"))["geosets"]:
                    world = [scale*v+(dx,dy,0)[j%3] for j,v in enumerate(g["verts"])]
                    geometry.append(["Ruins",world,g["indices"],g["uvs"],0,0,0,1])
            mount("Well_"+side,i,2048)
            mount("Causeway",i,1216)
            for g in parse_mdx_file(folder/f"Gate_{side}.mdx")["geosets"]:
                geometry.append(["Ruins",g["verts"],g["indices"],g["uvs"],i,2880,-128,.65 if i==2 else .88])
            for section in range(SECTORS):
                dx,dy = rotate(sector_origin(section),2560,i)
                for g in parse_mdx_file(folder/f"Rim_{side}_{section}.mdx")["geosets"]:
                    name = ("Ruins", "Stars", "Currents")[g["materialId"]]
                    world = [v+(dx,dy,0)[j%3] for j,v in enumerate(g["verts"])]
                    geometry.append([name,world,g["indices"],g["uvs"],0,0,0,1])
        for name in {g[0] for g in geometry}:
            decode_blp1_to_rgba(folder.parent/TILE_PATH if name=="Paving" else folder/(name+".blp")).save(temp/(name+".png"))
        (temp/"scene.json").write_text(json.dumps(geometry),encoding="utf8")
        subprocess.run([find_blender(),"-b","--factory-startup","--python-exit-code","1",
                        "-P",str(Path(__file__).resolve()),"--",work,str(output)],check=True)
        print(output)


def render():
    import bpy
    from math import radians
    work, output = sys.argv[-2:]
    work = Path(work)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 5
    scene.cycles.max_bounces = 1
    scene.cycles.use_denoising = True
    scene.render.resolution_x,scene.render.resolution_y = 1536,1344
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("Sky")
    scene.world.color = (.21,.25,.36)
    mats = {}
    for name,v,idx,uv,i,offset,z,scale in json.loads((Path(work)/"scene.json").read_text()):
        if name not in mats:
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
            nodes = mat.node_tree.nodes
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(str(Path(work)/(name+".png")))
            tex.image.alpha_mode = "NONE"
            if name in ("Stars","Currents"):
                light = nodes.new("ShaderNodeEmission")
                mat.node_tree.links.new(light.outputs[0],nodes["Material Output"].inputs[0])
                mat.node_tree.links.new(tex.outputs[0],light.inputs[0])
            else:
                bsdf = nodes["Principled BSDF"]
                bsdf.inputs["Roughness"].default_value = .8
                bsdf.inputs["Specular"].default_value = .1
                mat.node_tree.links.new(tex.outputs[0],bsdf.inputs[0])
            mats[name] = mat
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(list(zip(v[::3],v[1::3],v[2::3])),[],list(zip(idx[::3],idx[1::3],idx[2::3])))
        layer = mesh.uv_layers.new()
        for loop in mesh.loops:
            j = loop.vertex_index * 2
            layer.data[loop.index].uv = (uv[j],1-uv[j+1])
        obj = bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        mesh.materials.append(mats[name])
        obj.rotation_euler[2] = radians(-90*i)
        obj.location = (offset*[0,1,0,-1][i],offset*[1,0,-1,0][i],z)
        obj.scale = (scale,)*3
    bpy.ops.object.light_add(type="SUN",rotation=(radians(31),radians(-28),radians(-15)))
    bpy.context.object.data.energy = 3.1
    bpy.context.object.data.angle = .08
    bpy.ops.object.camera_add(location=(0,-6000,10392),rotation=(radians(30),0,0))
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 7936
    scene.camera.data.clip_end = 32000
    scene.render.filepath = output
    bpy.ops.render.render(write_still=True)
    # 保留西泉近景，并按扩大后的战斗镜头距离检查四门与台阶。
    scene.render.resolution_x,scene.render.resolution_y = 1280,720
    scene.camera.data.type = "PERSP"
    scene.camera.data.lens = 44
    scene.camera.location = (-2330,-1280,1880)
    scene.camera.rotation_euler[0] = radians(34)
    scene.render.filepath = str(Path(output).with_name("astral_court_west.png"))
    bpy.ops.render.render(write_still=True)
    from math import sin, cos
    scene.camera.data.lens = 34
    for side,x,y in [("north",0,2630),("east",2500,0),("south",0,-2690),("west",-2500,0)]:
        scene.camera.location = (x,y-2380*sin(radians(34)),2380*cos(radians(34)))
        scene.render.filepath = str(work / ("camera_"+side+".png"))
        bpy.ops.render.render(write_still=True)
    # Blender 嵌入环境不依赖 Pillow，直接用渲染像素拼出四向复核图。
    import numpy as np
    tiles = []
    for side in ("north","east","south","west"):
        img = bpy.data.images.load(str(work / ("camera_"+side+".png")))
        img.scale(768,432)
        tiles.append(np.array(img.pixels[:],dtype=np.float32).reshape(432,768,4))
    sheet = bpy.data.images.new("Four gates",width=1536,height=864)
    sheet.pixels.foreach_set(np.vstack([np.hstack(tiles[2:]),np.hstack(tiles[:2])]).ravel())
    sheet.filepath_raw = str(Path(output).with_name("astral_court_gates.png"))
    sheet.file_format = "PNG"
    sheet.save()


if __name__ == "__main__":
    if "--" in sys.argv:
        render()
    else:
        export()
