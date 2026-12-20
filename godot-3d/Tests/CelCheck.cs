using Astral;
using Astral.Core;
using System.Numerics;
using System.Text.Json;

internal static class CelCheck
{
    internal static void Run(string assets, Action<bool, string> check)
    {
        check(CelSurface.Zone(Hero.Redwing, "bang")==CelZone.Hair, "fringe highlight");
        check(CelSurface.Zone(Hero.Redwing, "fall.001")==CelZone.Hair, "hair batch suffix");
        check(CelSurface.Zone(Hero.Redwing, "deep_001")==CelZone.Hair, "sanitised material suffix");
        check(CelSurface.Zone(Hero.Redwing, "wine.001")==CelZone.Mixed, "hair lining mask");
        check(CelSurface.Zone(Hero.NineTail, "wine")==CelZone.Cloth, "kimono is not hair");
        check(CelSurface.Zone(Hero.NineTail, "fox_tail_fur")==CelZone.Fur, "fur ramp");
        check(CelSurface.Zone(Hero.NineTail, "hair_fine")==CelZone.Wisps, "thin flyaway");
        check(CelSurface.Zone(Hero.CenJi, "moon")==CelZone.Hair, "silver braid");
        check(CelSurface.Zone(null, "IrisScarlet")==CelZone.Detail, "eye independent of face ramp");
        check(CelSurface.Zone(null, "SkinScarlet")==CelZone.Skin, "scarlet limbs use the skin ramp");
        check(CelSurface.Zone(null, "Brocade")==CelZone.Brocade, "wing inlay");
        check(CelSurface.Zone(null, "orbital")==CelZone.Cloth, "unrecognised material is ordinary cloth");
        foreach (Hero h in Enum.GetValues<Hero>())
            Inspect(Path.Combine(assets, $"{h}Battle.glb"),h);
        Inspect(Path.Combine(assets,"ScarletVesper.glb"),null);
    }

    private static void Inspect(string path, Hero? hero)
    {
        void Require(bool condition,string what)
        {
            if (!condition) throw new InvalidDataException($"{Path.GetFileName(path)} {what}");
        }
        using var f = new BinaryReader(File.OpenRead(path));
        f.BaseStream.Position = 12;
        int size = f.ReadInt32();
        Require(f.ReadUInt32()==0x4e4f534a,"JSON chunk");
        using var doc = JsonDocument.Parse(f.ReadBytes(size));
        var root = doc.RootElement;
        int length = f.ReadInt32();
        Require(f.ReadUInt32()==0x004e4942,"BIN chunk");
        var data = f.ReadBytes(length);
        Require(data.Length==length,"truncated BIN");
        var views = root.GetProperty("bufferViews");
        var access = root.GetProperty("accessors");
        var mats = root.GetProperty("materials");
        var joints = root.GetProperty("skins")[0].GetProperty("joints");
        int head = Array.FindIndex(joints.EnumerateArray().ToArray(),
            j=>root.GetProperty("nodes")[j.GetInt32()].GetProperty("name").GetString()==
                (hero.HasValue?"Head":"Bone20"));
        Require(head>=0,"missing head joint");
        foreach (var mesh in root.GetProperty("meshes").EnumerateArray())
        {
            int faces = 0, hair = 0, eyes = 0, wing = 0;
            foreach (var p in mesh.GetProperty("primitives").EnumerateArray())
            {
                var a = p.GetProperty("attributes");
                string name = mats[p.GetProperty("material").GetInt32()].GetProperty("name").GetString()!;
                CelZone role = CelSurface.Zone(hero,name);
                if (role==CelZone.Face) faces++;
                if (role==CelZone.Hair) hair++;
                if (role==CelZone.Detail) eyes++;
                if (role==CelZone.Brocade) wing++;
                int count = access[a.GetProperty("POSITION").GetInt32()].GetProperty("count").GetInt32();
                int Start(string attribute, int type, string kind)
                {
                    var spec = access[a.GetProperty(attribute).GetInt32()];
                    var view = views[spec.GetProperty("bufferView").GetInt32()];
                    Require(spec.GetProperty("count").GetInt32()==count &&
                            spec.GetProperty("componentType").GetInt32()==type &&
                            spec.GetProperty("type").GetString()==kind &&
                            !view.TryGetProperty("byteStride", out _), name+" "+attribute);
                    return view.GetProperty("byteOffset").GetInt32()+
                        (spec.TryGetProperty("byteOffset",out var o)?o.GetInt32():0);
                }
                float At(int b) => BitConverter.ToSingle(data,b);
                Vector3 Vec(int b) => new(At(b),At(b+4),At(b+8));
                int normal=Start("NORMAL",5126,"VEC3");
                int tangent=hero.HasValue?Start("TANGENT",5126,"VEC4"):-1;
                bool guided=CelSurface.HasGuide(role);
                // CenJi's authored face chart is planar across the eyes, nose and
                // chin (165 mm across U). Check the model, regardless of camera yaw.
                bool portrait = hero==Hero.CenJi && role==CelZone.Face;
                int positions=portrait ? Start("POSITION",5126,"VEC3") : 0;
                int tex=portrait ? Start("TEXCOORD_0",5126,"VEC2") : 0;
                int landmarks=0;
                Require(a.TryGetProperty("TEXCOORD_1",out _)==guided,name+" guide/class mismatch");
                int guide=guided?Start("TEXCOORD_1",5126,"VEC2"):-1;
                int ids=Start("JOINTS_0",5121,"VEC4"), weights=Start("WEIGHTS_0",5126,"VEC4");
                float min=1,max=0;
                for (int i=0;i<count;i++)
                {
                    if (portrait)
                    {
                        Vector3 point=Vec(positions+12*i);
                        float u=At(tex+8*i);
                        if (point.Z>.057f && point.Y is >1.68f and <1.83f && u is >.04f and <.96f)
                        {
                            Require(MathF.Abs(point.X+.009f-(u-.5f)*.165f)<.0015f,
                                "selection pose baked into CenJi's face");
                            landmarks++;
                        }
                    }
                    var n=Vec(normal+12*i);
                    Require(MathF.Abs(n.LengthSquared()-1)<.001f,"non-unit normal");
                    if (tangent>=0)
                    {
                        var t=Vec(tangent+16*i);
                        Require(MathF.Abs(t.LengthSquared()-1)<.001f &&
                                MathF.Abs(Vector3.Dot(n,t))<.0002f &&
                                MathF.Abs(At(tangent+16*i+12))==1,"invalid tangent basis");
                    }
                    if (guided)
                    {
                        float x=At(guide+8*i), y=At(guide+8*i+4);
                        Require(x is >=0 and <=1 && y is >=0 and <=1,"invalid paint guide");
                        min=MathF.Min(min,x);
                        max=MathF.Max(max,x);
                    }
                    float sum=0;
                    for (int j=0;j<4;j++)
                    {
                        int joint=data[ids++];
                        float w=At(weights);
                        weights+=4;
                        sum+=w;
                        Require(joint<joints.GetArrayLength() && w is >=0 and <=1 && (w>0 || joint==0),
                                "invalid skin slot");
                        if (portrait && w>0) Require(joint==head,"CenJi face pulled by another joint");
                        if (!hero.HasValue && w>0 && role is CelZone.Face or CelZone.Detail or CelZone.Hair)
                            Require(joint==head,"detached head layer");
                    }
                    Require(MathF.Abs(sum-1)<.0002f,"unnormalized weights");
                }
                if (role==CelZone.Face) Require(min<.1f && max>.73f, "lost forehead mask");
                if (portrait) Require(landmarks>300,"insufficient CenJi face chart coverage");
            }
            Require(faces==1 && hair>0,"missing face or hair");
            if (!hero.HasValue) Require(eyes==2 && wing==1,"missing iris, lash or wing layer");
        }
        Console.WriteLine($"PASS {Path.GetFileName(path)} cel guides, skin and surface basis");
    }
}
