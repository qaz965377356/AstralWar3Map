using Godot;
using Astral.Core;
using System.Collections.Generic;
using System;

namespace Astral;

internal sealed class Illustrator
{
    private readonly Shader shader=GD.Load<Shader>("res://Effects/Illustration.gdshader");
    private readonly Shader contour=GD.Load<Shader>("res://Effects/Contour.gdshader");
    private readonly Dictionary<StandardMaterial3D,ShaderMaterial> cache=new();
    private readonly Color rim,ink,sheen;
    private readonly Hero? character;

    public Illustrator(Hero? hero)
    {
        character=hero;
        sheen=hero switch {
            Hero.CenJi=>new("f5ecff"), Hero.NineTail=>new("ffe3ed"),
            Hero.Redwing=>new("e493b0"), _=>new("c1d4ff")
        };
        rim=hero switch {Hero.CenJi=>new("bad7ff"), Hero.NineTail=>new("f8b6ff"),_=>new("ff9fbc")};
        ink=hero switch {Hero.CenJi=>new("28162d"), Hero.NineTail=>new("341637"),_=>new("200c21")};
    }

    public ShaderMaterial Pen(float width)
    {
        var m=new ShaderMaterial{Shader=contour};
        m.SetShaderParameter("ink",ink);
        m.SetShaderParameter("weight",width);
        return m;
    }

    public ShaderMaterial Coat(StandardMaterial3D mat)
    {
        if(cache.TryGetValue(mat,out var result)) return result;
        var m=new ShaderMaterial{Shader=shader};
        string name=mat.ResourceName.ToLowerInvariant();
        var zone=CelSurface.Zone(character,name);
        bool face=zone==CelZone.Face;
        bool flesh=face || zone==CelZone.Skin;
        bool hair=zone is CelZone.Hair or CelZone.Wisps or CelZone.Mixed;
        bool eye=zone==CelZone.Detail;
        if(mat.AlbedoTexture is {} tex) m.SetShaderParameter("paint",tex);
        m.SetShaderParameter("pigment",mat.AlbedoColor);
        m.SetShaderParameter("colour_mesh",mat.VertexColorUseAsAlbedo);
        m.SetShaderParameter("metal",mat.Metallic);
        m.SetShaderParameter("cutout",mat.Transparency!=BaseMaterial3D.TransparencyEnum.Disabled);
        m.SetShaderParameter("flesh",flesh);
        m.SetShaderParameter("face",face);
        m.SetShaderParameter("hair",hair);
        m.SetShaderParameter("fur",zone==CelZone.Fur);
        m.SetShaderParameter("mixed_hair",zone==CelZone.Mixed);
        m.SetShaderParameter("sheen",sheen);
        m.SetShaderParameter("eye",eye);
        m.SetShaderParameter("reflection",rim);
        if(!eye && zone!=CelZone.Wisps && !name.Contains("fine") && !name.Contains("edge"))
        {
            var pen=Pen(face ? .74f : hair ? .61f : zone==CelZone.Fur ? .44f : mat.Metallic>.25f ? .43f : 1.03f);
            pen.SetShaderParameter("guided",CelSurface.HasGuide(zone));
            if(hair) pen.SetShaderParameter("ink",ink.Lerp(rim,.17f));
            m.NextPass=pen;
        }
        cache.Add(mat,m);
        return m;
    }

    public void Dress(MeshInstance3D item)
    {
        for(int i=0;i<item.Mesh.GetSurfaceCount();i++)
            if(item.Mesh.SurfaceGetMaterial(i) is StandardMaterial3D m)
                item.SetSurfaceOverrideMaterial(i,Coat(m));
    }
}
