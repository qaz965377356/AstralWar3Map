using System.Text.Json;
using Astral.Core;

static class AssetCheck
{
    // The project's Blender profile exports densely packed, embedded glTF 2 data.
    public static void Run(string path, Hero? hero=null)
    {
        using var reader = new BinaryReader(File.OpenRead(path));
        static void Require(bool ok, string context)
        {
            if (!ok) throw new InvalidDataException(context);
        }
        Require(reader.ReadUInt32()==0x46546c67 && reader.ReadUInt32()==2 &&
                reader.ReadUInt32()==reader.BaseStream.Length,"GLB header");
        var length=reader.ReadInt32();
        Require(reader.ReadUInt32()==0x4e4f534a,"JSON chunk");
        using var json=JsonDocument.Parse(reader.ReadBytes(length));
        var g=json.RootElement;
        int n=reader.ReadInt32();
        Require(reader.ReadUInt32()==0x004e4942,"Binary chunk");
        var data=reader.ReadBytes(n);
        Require(data.Length==n,"Truncated binary data");
        var views=g.GetProperty("bufferViews");
        var access=g.GetProperty("accessors");
        foreach(var view in views.EnumerateArray())
            Require(Offset(view)+view.GetProperty("byteLength").GetInt32()<=n,"Invalid binary range");
        foreach(var a in access.EnumerateArray())
        {
            if(a.GetProperty("componentType").GetInt32()!=5126) continue;
            int columns=a.GetProperty("type").GetString() switch
            {
                "SCALAR"=>1,"VEC2"=>2,"VEC3"=>3,"VEC4"=>4,"MAT4"=>16,_=>throw new InvalidDataException()
            };
            var view=views[a.GetProperty("bufferView").GetInt32()];
            int bytes=4*columns*a.GetProperty("count").GetInt32();
            Require(!view.TryGetProperty("byteStride",out _) && Offset(a)+bytes<=view.GetProperty("byteLength").GetInt32(),"Accessor bounds");
            for(int i=0;i<bytes;i+=4)
                Require(float.IsFinite(BitConverter.ToSingle(data,Offset(view)+Offset(a)+i)),"NaN/Inf in geometry or animation");
        }
        var names=g.GetProperty("animations").EnumerateArray().Select(a=>a.GetProperty("name").GetString() ?? throw new InvalidDataException("Missing clip name")).ToArray();
        foreach(var clip in new[]{"Idle","Walk","Guard","Slash"}) Require(names.Contains(clip),clip);
        var nodes=g.GetProperty("nodes");
        var joints=g.GetProperty("skins")[0].GetProperty("joints").EnumerateArray()
            .Select(j=>nodes[j.GetInt32()].GetProperty("name").GetString() ?? throw new InvalidDataException("Missing joint name")).ToArray();
        string[] bones=hero.HasValue ? ["Root","Head","Hair","HandR","HandL","ThighL","ThighR","FootR","FootL"]
                                     : ["Head","Grip","Open","Fold","Sword","ThighL","ThighR"];
        foreach(var bone in bones) Require(joints.Contains(bone),bone);
        if (hero==Hero.CenJi) Require(joints.Contains("Parasol"),"parasol grip");
        if (hero.HasValue)
        {
            var lengths=new Dictionary<string,int> { ["Run"]=18,["Walk"]=26,["Dodge"]=21,["Idle"]=96,["Guard"]=24,["Slash"]=10 };
            Require(lengths.Keys.ToHashSet().SetEquals(names),"battle clips");
            foreach(var clip in g.GetProperty("animations").EnumerateArray())
            {
                int frames=lengths[clip.GetProperty("name").GetString()!];
                foreach(var sampler in clip.GetProperty("samplers").EnumerateArray())
                {
                    var times=access[sampler.GetProperty("input").GetInt32()];
                    Require(times.GetProperty("count").GetInt32()==frames+1 &&
                        times.GetProperty("min")[0].GetSingle()==0 &&
                        Math.Abs(times.GetProperty("max")[0].GetSingle()-frames/30f)<.0001f,"clip timing");
                }
            }
        }
        var images=g.GetProperty("images");
        Require(images.GetArrayLength()==(hero==Hero.Redwing ? 24 : 3) && images.EnumerateArray().All(a=>a.TryGetProperty("bufferView",out _)),"Embedded textures");
        int tris=0;
        foreach(var prim in g.GetProperty("meshes")[0].GetProperty("primitives").EnumerateArray())
        {
            var attr=prim.GetProperty("attributes");
            foreach(var key in new[]{"POSITION","NORMAL","TEXCOORD_0","JOINTS_0","WEIGHTS_0"})
                Require(attr.TryGetProperty(key,out _),key);
            if (hero.HasValue)
            {
                JsonElement Stream(string key) => access[attr.GetProperty(key).GetInt32()];
                int Start(JsonElement stream) => Offset(views[stream.GetProperty("bufferView").GetInt32()])+Offset(stream);
                int count=Stream("POSITION").GetProperty("count").GetInt32();
                foreach(string key in new[]{"TANGENT","COLOR_0","JOINTS_0","WEIGHTS_0"})
                    Require(Stream(key).GetProperty("count").GetInt32()==count,key);
                var joint=Stream("JOINTS_0");
                var weight=Stream("WEIGHTS_0");
                Require(joint.GetProperty("componentType").GetInt32()==5121 &&
                        weight.GetProperty("componentType").GetInt32()==5126,"skin storage");
                int ids=Start(joint),weights=Start(weight);
                for(int v=0;v<count;v++)
                {
                    float sum=0;
                    for(int j=0;j<4;j++)
                    {
                        Require(data[ids++]<joints.Length,"joint out of range");
                        float w=BitConverter.ToSingle(data,weights);
                        weights+=4;
                        Require(w>=0 && w<=1,"bad skin weight");
                        sum+=w;
                    }
                    Require(Math.Abs(sum-1)<.0002f,"weights not normalized");
                }
            }
            tris+=access[prim.GetProperty("indices").GetInt32()].GetProperty("count").GetInt32()/3;
        }
        Console.WriteLine($"PASS {Path.GetFileName(path)}: {tris} triangles, {joints.Length} joints, {names.Length} clips, {images.GetArrayLength()} textures");
    }

    private static int Offset(JsonElement element) => element.TryGetProperty("byteOffset", out var v) ? v.GetInt32() : 0;
}
