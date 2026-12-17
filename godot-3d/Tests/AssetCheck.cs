using System.Text.Json;

static class AssetCheck
{
    // The project's Blender profile exports densely packed, embedded glTF 2 data.
    public static void Run(string path)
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
        var names=g.GetProperty("animations").EnumerateArray().Select(a=>a.GetProperty("name").GetString()).ToArray();
        foreach(var clip in new[]{"Idle","Walk","Guard","Slash"}) Require(names.Contains(clip),clip);
        var nodes=g.GetProperty("nodes");
        var joints=g.GetProperty("skins")[0].GetProperty("joints").EnumerateArray()
            .Select(j=>nodes[j.GetInt32()].GetProperty("name").GetString()).ToArray();
        foreach(var bone in new[]{"Head","Grip","Open","Fold","Sword","ThighL","ThighR"}) Require(joints.Contains(bone),bone);
        var images=g.GetProperty("images");
        Require(images.GetArrayLength()==3 && images.EnumerateArray().All(a=>a.TryGetProperty("bufferView",out _)),"Embedded textures");
        int tris=0;
        foreach(var prim in g.GetProperty("meshes")[0].GetProperty("primitives").EnumerateArray())
        {
            var attr=prim.GetProperty("attributes");
            foreach(var key in new[]{"POSITION","NORMAL","TEXCOORD_0","JOINTS_0","WEIGHTS_0"})
                Require(attr.TryGetProperty(key,out _),key);
            tris+=access[prim.GetProperty("indices").GetInt32()].GetProperty("count").GetInt32()/3;
        }
        Console.WriteLine($"PASS GLB: {tris} triangles, {joints.Length} joints, {names.Length} clips, {images.GetArrayLength()} textures");
    }

    private static int Offset(JsonElement element) => element.TryGetProperty("byteOffset", out var v) ? v.GetInt32() : 0;
}
