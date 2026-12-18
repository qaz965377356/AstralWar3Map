using System.Text.Json;
using Astral.Core;

static class AssetCheck
{
    private static readonly Dictionary<string, int> BattleClips = new()
    {
        ["Idle"] = 96,
        ["Walk"] = 28,
        ["Run"] = 20,
        ["Dodge"] = 22,
        ["Guard"] = 32,
        ["Slash1"] = 18,
        ["Slash2"] = 18,
        ["Slash3"] = 20,
        ["Slash4"] = 24,
    };

    private static readonly HashSet<string> LoopClips = ["Idle", "Walk", "Run", "Guard"];

    // The project's Blender profile exports densely packed, embedded glTF 2 data.
    public static void Run(string path, Hero? hero = null)
    {
        using var reader = new BinaryReader(File.OpenRead(path));
        static void Require(bool ok, string context)
        {
            if (!ok) throw new InvalidDataException(context);
        }
        Require(reader.ReadUInt32() == 0x46546c67 && reader.ReadUInt32() == 2 &&
                reader.ReadUInt32() == reader.BaseStream.Length, "GLB header");
        var length = reader.ReadInt32();
        Require(reader.ReadUInt32() == 0x4e4f534a, "JSON chunk");
        using var json = JsonDocument.Parse(reader.ReadBytes(length));
        var g = json.RootElement;
        int n = reader.ReadInt32();
        Require(reader.ReadUInt32() == 0x004e4942, "Binary chunk");
        var data = reader.ReadBytes(n);
        Require(data.Length == n, "Truncated binary data");
        var views = g.GetProperty("bufferViews");
        var access = g.GetProperty("accessors");
        foreach (var view in views.EnumerateArray())
            Require(Offset(view) + view.GetProperty("byteLength").GetInt32() <= n, "Invalid binary range");
        foreach (var a in access.EnumerateArray())
        {
            if (a.GetProperty("componentType").GetInt32() != 5126) continue;
            int columns = a.GetProperty("type").GetString() switch
            {
                "SCALAR" => 1, "VEC2" => 2, "VEC3" => 3, "VEC4" => 4, "MAT4" => 16, _ => throw new InvalidDataException()
            };
            var view = views[a.GetProperty("bufferView").GetInt32()];
            int bytes = 4 * columns * a.GetProperty("count").GetInt32();
            Require(!view.TryGetProperty("byteStride", out _) && Offset(a) + bytes <= view.GetProperty("byteLength").GetInt32(), "Accessor bounds");
            for (int i = 0; i < bytes; i += 4)
                Require(float.IsFinite(BitConverter.ToSingle(data, Offset(view) + Offset(a) + i)), "NaN/Inf in geometry or animation");
        }
        var names = g.GetProperty("animations").EnumerateArray()
            .Select(a => a.GetProperty("name").GetString() ?? throw new InvalidDataException("Missing clip name")).ToArray();
        var nodes = g.GetProperty("nodes");
        var joints = g.GetProperty("skins")[0].GetProperty("joints").EnumerateArray()
            .Select(j => nodes[j.GetInt32()].GetProperty("name").GetString() ?? throw new InvalidDataException("Missing joint name")).ToArray();

        if (!hero.HasValue)
        {
            foreach (var clip in new[] { "Idle", "Walk", "Guard", "Slash" }) Require(names.Contains(clip), clip);
            foreach (var bone in new[] { "Head", "Grip", "Open", "Fold", "Sword", "ThighL", "ThighR" }) Require(joints.Contains(bone), bone);
        }
        else
        {
            string[] coreBones =
            [
                "Root", "Hips", "Spine", "Chest", "Neck", "Head", "Hair",
                "ShoulderL", "ShoulderR", "ArmL", "ArmR", "ForeL", "ForeR", "HandL", "HandR",
                "ThighL", "ThighR", "ShinL", "ShinR", "FootL", "FootR", "ToeL", "ToeR"
            ];
            foreach (var bone in coreBones) Require(joints.Contains(bone), $"{hero} missing core bone {bone}");

            string[] heroBones = hero.Value switch
            {
                Hero.CenJi => ["Parasol", "Braid", "Tassel", "Sleeve", "TrainL", "HemL", "TrainR", "HemR"],
                Hero.Redwing => ["Blade", "FistR", "Saya", "Ends", "SkirtF", "SkirtB", "SkirtL", "SkirtR"],
                Hero.NineTail => [
                    "EarL", "EarR", "HairL", "HairEndL", "HairR", "HairEndR",
                    "SleeveL", "SleeveEndL", "SleeveR", "SleeveEndR",
                    "RibbonL", "RibbonMidL", "RibbonEndL", "RibbonR", "RibbonMidR", "RibbonEndR",
                    "SkirtF", "SkirtB", "SkirtL", "SkirtR",
                    "Tail01", "Tail02", "Tail03", "Tail04"
                ],
                _ => []
            };
            foreach (var bone in heroBones) Require(joints.Contains(bone), $"{hero} missing hero bone {bone}");

            if (hero == Hero.Redwing)
            {
                bool Attached(string child, string parent)
                {
                    var bone = nodes.EnumerateArray().Single(node => node.GetProperty("name").GetString() == parent);
                    return bone.TryGetProperty("children", out var children) && children.EnumerateArray()
                        .Any(id => nodes[id.GetInt32()].GetProperty("name").GetString() == child);
                }
                Require(Attached("Blade", "FistR") && Attached("FistR", "HandR"), "katana detached from right palm");
                Require(Attached("Saya", "Hips"), "saya must stay on the belt when left hand takes the grip");
            }

            Require(BattleClips.Keys.ToHashSet().SetEquals(names), $"{hero} battle clips mismatch: {string.Join(",", names)}");
            foreach (var clip in g.GetProperty("animations").EnumerateArray())
            {
                string clipName = clip.GetProperty("name").GetString()!;
                int frames = BattleClips[clipName];
                bool isLoop = LoopClips.Contains(clipName);
                // Compare each local key to the GLB bind pose. Checking only the
                // first key would miss a displaced joint held for the whole clip.
                foreach (var channel in clip.GetProperty("channels").EnumerateArray())
                {
                    var target = channel.GetProperty("target");
                    if (target.GetProperty("path").GetString() != "translation") continue;
                    var node = nodes[target.GetProperty("node").GetInt32()];
                    var bone = node.GetProperty("name").GetString()!;
                    if (bone == "Hips" || bone.StartsWith("Skirt") || bone.StartsWith("Sleeve")) continue;
                    var sampler = clip.GetProperty("samplers")[channel.GetProperty("sampler").GetInt32()];
                    var track = access[sampler.GetProperty("output").GetInt32()];
                    Require(track.GetProperty("type").GetString() == "VEC3" &&
                        track.GetProperty("componentType").GetInt32() == 5126 &&
                        track.GetProperty("count").GetInt32() == frames + 1, $"{clipName} {bone} translation format");
                    int start = Offset(views[track.GetProperty("bufferView").GetInt32()]) + Offset(track);
                    bool hasRest = node.TryGetProperty("translation", out var rest);
                    for (int key = 0; key <= frames; key++)
                    {
                        float distance2 = 0;
                        for (int axis = 0; axis < 3; axis++)
                        {
                            float delta = BitConverter.ToSingle(data, start + (key * 3 + axis) * 4)
                                - (hasRest ? rest[axis].GetSingle() : 0);
                            distance2 += delta * delta;
                        }
                        if (distance2 > .01f * .01f)
                            throw new InvalidDataException($"{hero} {clipName} frame {key} {bone} local displacement {MathF.Sqrt(distance2) * 1000:F2} mm > 10 mm");
                    }
                }
                foreach (var sampler in clip.GetProperty("samplers").EnumerateArray())
                {
                    var times = access[sampler.GetProperty("input").GetInt32()];
                    Require(times.GetProperty("count").GetInt32() == frames + 1 &&
                        times.GetProperty("min")[0].GetSingle() == 0 &&
                        Math.Abs(times.GetProperty("max")[0].GetSingle() - frames / 30f) < .0001f, $"{hero} {clipName} clip timing");

                    if (isLoop)
                    {
                        // Verify loop seam closure: first keyframe matches last keyframe (handling quaternion q == -q).
                        var output = access[sampler.GetProperty("output").GetInt32()];
                        int cols = output.GetProperty("type").GetString() switch { "VEC3" => 3, "VEC4" => 4, _ => 0 };
                        if (cols > 0)
                        {
                            var view = views[output.GetProperty("bufferView").GetInt32()];
                            int start = Offset(view) + Offset(output);
                            int count = output.GetProperty("count").GetInt32();
                            int last = start + (count - 1) * cols * 4;
                            float dPos = 0f, dNeg = 0f;
                            for (int c = 0; c < cols; c++)
                            {
                                float a0 = BitConverter.ToSingle(data, start + c * 4);
                                float a1 = BitConverter.ToSingle(data, last + c * 4);
                                dPos = Math.Max(dPos, Math.Abs(a0 - a1));
                                dNeg = Math.Max(dNeg, Math.Abs(a0 + a1));
                            }
                            float diff = cols == 4 ? Math.Min(dPos, dNeg) : dPos;
                            Require(diff < 0.002f, $"{hero} {clipName} loop seam mismatch ({diff})");
                        }
                    }
                }
            }
        }

        var images = g.GetProperty("images");
        int expectedImages = hero switch
        {
            Hero.CenJi => 5,
            Hero.Redwing => 24,
            Hero.NineTail => 26,
            _ => 3
        };
        Require(images.GetArrayLength() == expectedImages && images.EnumerateArray().All(a => a.TryGetProperty("bufferView", out _)), "Embedded textures");

        var meshes = g.GetProperty("meshes");
        int detail = 0;
        if (hero.HasValue)
        {
            Require(meshes.GetArrayLength() == 2, $"{hero} needs a menu and a field mesh");
            foreach (var mat in g.GetProperty("materials").EnumerateArray())
            {
                if (!mat.TryGetProperty("normalTexture", out var normal)) continue;
                var color = mat.GetProperty("pbrMetallicRoughness").GetProperty("baseColorTexture");
                int Source(JsonElement slot) => g.GetProperty("textures")[slot.GetProperty("index").GetInt32()]
                    .GetProperty("source").GetInt32();
                Require(Source(normal) != Source(color), $"{hero} base color used as a normal");
            }
        }
        for (int layer = 0; layer < meshes.GetArrayLength(); layer++)
        {
            var weighted = new bool[joints.Length];
            if (hero.HasValue)
            {
                string label = $"{hero}{(layer == 0 ? "Battle" : "Field")}";
                var node = nodes.EnumerateArray().Single(n => n.TryGetProperty("mesh", out var m) && m.GetInt32() == layer);
                Require(node.GetProperty("skin").GetInt32() == 0 && node.GetProperty("name").GetString() == label,
                    $"Missing skinned node {label}");
            }
            int tris = 0;
            foreach (var prim in meshes[layer].GetProperty("primitives").EnumerateArray())
            {
                var attr = prim.GetProperty("attributes");
                foreach (var key in new[] { "POSITION", "NORMAL", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0" })
                    Require(attr.TryGetProperty(key, out _), key);
                if (hero.HasValue)
                {
                    JsonElement Stream(string key) => access[attr.GetProperty(key).GetInt32()];
                    int Start(JsonElement stream) => Offset(views[stream.GetProperty("bufferView").GetInt32()]) + Offset(stream);
                    int count = Stream("POSITION").GetProperty("count").GetInt32();
                    foreach (string key in new[] { "TANGENT", "COLOR_0", "JOINTS_0", "WEIGHTS_0" })
                        Require(Stream(key).GetProperty("count").GetInt32() == count, key);
                    var index = access[prim.GetProperty("indices").GetInt32()];
                    int indexCount = index.GetProperty("count").GetInt32();
                    Require(index.GetProperty("componentType").GetInt32() == 5123 && indexCount > 0 && indexCount % 3 == 0,
                        $"{hero} expected triangles with 16-bit indices");
                    int start = Start(index);
                    for (int i = 0; i < indexCount; ++i)
                        Require(BitConverter.ToUInt16(data, start + 2 * i) < count, "Index out of range");
                    var joint = Stream("JOINTS_0");
                    var weight = Stream("WEIGHTS_0");
                    Require(joint.GetProperty("componentType").GetInt32() == 5121 &&
                            weight.GetProperty("componentType").GetInt32() == 5126, "skin storage");
                    int ids = Start(joint), weights = Start(weight);
                    for (int v = 0; v < count; v++)
                    {
                        float sum = 0;
                        for (int j = 0; j < 4; j++)
                        {
                            int jointId = data[ids++];
                            Require(jointId < joints.Length, "joint out of range");
                            float w = BitConverter.ToSingle(data, weights);
                            weights += 4;
                            Require(w >= 0 && w <= 1, "bad skin weight");
                            if (w > 0) weighted[jointId] = true;
                            sum += w;
                        }
                        Require(Math.Abs(sum - 1) < .0002f, "weights not normalized");
                    }
                }
                tris += access[prim.GetProperty("indices").GetInt32()].GetProperty("count").GetInt32() / 3;
            }
            if (hero == Hero.Redwing)
                foreach (string key in new[] { "Blade", "FistR", "HandL", "Saya" })
                    Require(weighted[Array.IndexOf(joints, key)], $"unbound Redwing {key}, mesh {layer}");
            if (hero == Hero.NineTail)
                Require(tris <= 220000, $"NineTail triangle budget exceeded: {tris}");

            if (layer == 0) detail = tris;
            else if (hero.HasValue) Require(tris < detail, $"{hero} field mesh did not reduce geometry");
            Console.WriteLine($"PASS {Path.GetFileName(path)} mesh {layer}: {tris} triangles, {joints.Length} joints, {names.Length} clips, {images.GetArrayLength()} textures");
        }
    }

    private static int Offset(JsonElement element) => element.TryGetProperty("byteOffset", out var v) ? v.GetInt32() : 0;
}
