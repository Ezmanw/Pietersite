#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix; float qt_Opacity;
    float theta;   // where the light is
    float polish;  // 0 = raw rock, 1 = fully polished
};
layout(binding = 1) uniform sampler2D albedo;
layout(binding = 2) uniform sampler2D fibre;
void main() {
    vec2 uv = qt_TexCoord0;
    vec3 col = texture(albedo, uv).rgb, f = texture(fibre, uv).rgb;
    vec2 dir = f.rg * 2.0 - 1.0;                       // cos 2a, sin 2a
    float along = 0.5 + 0.5 * (dir.x * cos(2.0 * theta) + dir.y * sin(2.0 * theta));  // cos^2(a - theta)
    float flash = pow(clamp(along, 0.0, 1.0), 2.5);
    vec3 done = col * (0.26 + 1.7 * flash * (0.45 + 0.9 * f.b));
    done /= 1.0 + 0.18 * done;
    float g = dot(col, vec3(0.35, 0.45, 0.2));
    vec3 raw = mix(vec3(g), col, 0.18) * 0.5 + vec3(0.045, 0.043, 0.046) + 0.05 * (f.b - 0.5);
    // the polish line: slanted, and a little ragged where it follows the strands
    float at = uv.x * 0.82 + (1.0 - uv.y) * 0.18 + 0.02 * (f.b - 0.5);
    float edge = polish * 1.04 - 0.02;
    float m = smoothstep(edge + 0.004, edge - 0.004, at);
    float wet = exp(-pow((at - edge) / 0.006, 2.0)) * step(0.001, polish) * step(polish, 0.999);
    fragColor = vec4(mix(raw, done, m) + wet * (col * 2.2 + 0.12), 1.0) * qt_Opacity;
}
