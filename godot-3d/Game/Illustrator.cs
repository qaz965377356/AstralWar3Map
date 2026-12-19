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
    private readonly Color rim,ink;

    public Illustrator(Hero? hero)
    {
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

    public ShaderMaterial Coat(StandardMaterial3D mat,bool portrait=false)
    {
        if(cache.TryGetValue(mat,out var result)) return result;
        var m=new ShaderMaterial{Shader=shader};
        string name=mat.ResourceName.ToLowerInvariant();
        bool face=portrait || name is "rose porcelain" or "face" or "face_porcelain";
        bool flesh=face || name.StartsWith("skin") || name.StartsWith("peach");
        bool hair=name.Contains("hair") || name.StartsWith("tail") ||
            name is "moon" or "roots" or "frost" or "pearlgrey" or "slate" or "sweep" or "blue" or "silvery";
        bool eye=name.Contains("iris") || name.StartsWith("lash") || name=="sclera" || name=="kohl" || name=="lid";
        if(mat.AlbedoTexture is {} tex) m.SetShaderParameter("paint",tex);
        m.SetShaderParameter("pigment",mat.AlbedoColor);
        m.SetShaderParameter("colour_mesh",mat.VertexColorUseAsAlbedo);
        m.SetShaderParameter("metal",mat.Metallic);
        m.SetShaderParameter("cutout",mat.Transparency!=BaseMaterial3D.TransparencyEnum.Disabled);
        m.SetShaderParameter("flesh",flesh);
        m.SetShaderParameter("face",face);
        m.SetShaderParameter("hair",hair);
        m.SetShaderParameter("eye",eye);
        m.SetShaderParameter("reflection",rim);
        if(!eye && !name.Contains("fine") && !name.Contains("edge"))
        {
            var pen=Pen(face ? .65f : hair ? .43f : mat.Metallic>.25f ? .43f : 1.03f);
            if(hair) pen.SetShaderParameter("ink",ink.Lerp(rim,.31f));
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
