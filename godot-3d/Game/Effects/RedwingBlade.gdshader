shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;

// First strip: distance along the blade and age of the sampled pose.
// Second strip: centred at u=3, camera-facing, visible even edge-on.
uniform float strength : hint_range(0.0, 1.0) = 1.0;

void fragment() {
    vec3 rose = vec3(1.0, 0.055, 0.18);
    vec3 warm = vec3(1.0, 0.58, 0.29);
    vec3 shine;
    if (UV.x < 1.5) {
        float u = clamp(UV.x, 0.0, 1.0);
        float fade = 1.0 - smoothstep(0.0, 1.0, UV.y);
        float arc = abs(u - 0.915);
        float veil = smoothstep(0.08, 0.83, u) * (1.0 - smoothstep(0.87, 1.0, u));
        shine = rose * (0.48 * veil + 0.72 * exp(-arc * 15.0));
        shine += warm * 2.1 * exp(-arc * 47.0);
        shine *= fade;
    } else {
        float width = abs(UV.x - 3.0);
        float ends = smoothstep(0.0, 0.17, UV.y) * (1.0 - smoothstep(0.90, 1.0, UV.y));
        shine = rose * 1.1 * exp(-width * 4.8);
        shine += vec3(2.9, 2.0, 1.45) * exp(-width * width * 88.0);
        shine *= ends * (1.0 - smoothstep(0.74, 1.0, width));
    }
    ALBEDO = shine;
    ALPHA = strength;
}
