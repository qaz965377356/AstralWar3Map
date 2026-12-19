using Astral.Core;

namespace Astral;

// Keep material classification independent of the order in which the glTF
// importer builds surfaces. Both mesh levels and the offline checks use this table.
internal enum CelZone { Cloth, Face, Skin, Detail, Hair, Wisps, Mixed, Fur, Brocade }

internal static class CelSurface
{
    internal static CelZone Zone(Hero? hero, string material)
    {
        string name = material.Trim().ToLowerInvariant();
        // A shared material may have Blender's .001 suffix or a sanitised _001.
        if (name.Length > 4 && name[^4] is '.' or '_' &&
            char.IsAsciiDigit(name[^3]) && char.IsAsciiDigit(name[^2]) && char.IsAsciiDigit(name[^1]))
            name = name[..^4];
        if (name is "rose porcelain" or "rose_porcelain" or "face" or "face_porcelain" or "porcelainscarlet")
            return CelZone.Face;
        if (name.StartsWith("skin") || name.StartsWith("peach") ||
            name is "bare_leg_skin" or "porcelain hand" or "porcelain_hand")
            return CelZone.Skin;
        if (name.Contains("iris") || name.StartsWith("lash") ||
            name is "eyeliner" or "lid" or "kohl" or "sclera" or "brow" or "lipline")
            return CelZone.Detail;
        return (hero, name) switch
        {
            (Hero.Redwing, "faceted garnet" or "faceted_garnet" or "flush") => CelZone.Detail,
            (Hero.Redwing, "sweep" or "blue" or "bang" or "fall" or "under" or "deep") => CelZone.Hair,
            (Hero.Redwing, "gossamer") => CelZone.Wisps,
            (Hero.Redwing, "navyink" or "wine" or "liner") => CelZone.Mixed,
            (Hero.NineTail, "hair_fine" or "hair_edge") => CelZone.Wisps,
            (Hero.NineTail, "hair_bang" or "hair_fall" or "hair_shadow" or "hair_sweep") => CelZone.Hair,
            (Hero.NineTail, "glaze" or "shell" or "cinnamon" or "carmine") => CelZone.Detail,
            (Hero.NineTail, "frost" or "silvery" or "fox_tail_fur" or "fox_ear_coat" or "ear_edge") => CelZone.Fur,
            (Hero.CenJi, "moon" or "roots" or "frost" or "pearlgrey" or "slate") => CelZone.Hair,
            (Hero.CenJi, "black" or "white" or "rose") => CelZone.Detail,
            (null, "hairscarlet") => CelZone.Hair,
            (null, "brocade") => CelZone.Brocade,
            _ => CelZone.Cloth
        };
    }

    internal static bool HasGuide(CelZone zone) =>
        zone is CelZone.Face or CelZone.Hair or CelZone.Wisps or CelZone.Mixed;
}
