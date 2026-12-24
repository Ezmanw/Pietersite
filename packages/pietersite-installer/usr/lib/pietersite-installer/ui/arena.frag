#version 440
// The ping pong table: the same stone, in the dark, lit by the ball.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix; float qt_Opacity;
    float aspect;
    float seam;     // where blue stops and red starts, 0 to 1
    float picked;    // -1 = blue picked, 1 = red picked, 0 = playing
    vec4 ball;      // x, y, brightness, whose hit it was (0 blue, 1 red)
    vec4 pads;      // y of each paddle, then how recently each was hit
    vec4 r0; vec4 r1; vec4 r2; vec4 r3;       // ripples: x, y, age, strength
    vec4 t01; vec4 t23; vec4 t45; vec4 t67;   // where the ball has just been
    vec4 flood;     // whole-side flash: blue, red
};
layout(binding = 1) uniform sampler2D albedo;
layout(binding = 2) uniform sampler2D fibre;

float ring(vec4 r, vec2 p) {
    float d = distance(p, vec2(r.x * aspect, r.y)), front = r.z * 1.5;
    return r.w * exp(-pow((d - front) / 0.045, 2.0)) * exp(-r.z * 2.6);
}
float seg(vec2 p, vec2 a, vec2 b) {
    a.x *= aspect; b.x *= aspect; vec2 ab = b - a;
    return distance(p, a + ab * clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0));
}
float trail(vec2 p, vec2 a, vec2 b, float k) { float w = 0.034 * k; return k * k * exp(-pow(seg(p, a, b) / w, 2.0)); }

void main() {
    vec2 uv = qt_TexCoord0, p = vec2(uv.x * aspect, uv.y);
    vec3 f = texture(fibre, uv).rgb, c = texture(albedo, uv).rgb;
    float strand = clamp(max(c.r, max(c.g, c.b)) * 1.15, 0.0, 1.0);
    vec2 dir = normalize(f.rg * 2.0 - 1.0 + 1e-4);

    // whose ground this is, with the border running ragged along the strands
    float s = uv.x + (uv.y - 0.5) * 0.10 + 0.05 * (f.b - 0.5) + 0.012 * dir.y;
    float red = smoothstep(-0.006, 0.006, s - seam), border = exp(-pow((s - seam) / 0.006, 2.0));
    vec3 blueC = mix(vec3(0.02, 0.07, 0.22), vec3(0.20, 0.45, 0.95), strand);
    vec3 redC  = mix(vec3(0.20, 0.03, 0.01), vec3(1.00, 0.30, 0.12), strand);
    vec3 ground = mix(blueC, redC, red) * (0.25 + strand);

    // light from the ball: fibres shine when they lie across it, as they do in the hand
    vec2 to = p - vec2(ball.x * aspect, ball.y); float d = length(to);
    float a2 = 2.0 * atan(to.y, to.x), across = 0.5 - 0.5 * (dir.x * cos(a2) + dir.y * sin(a2));
    float shine = 0.25 + 1.5 * across * across;
    float light = 0.055 + ball.z * shine * (0.95 * exp(-d * d * 9.0) + 0.30 * exp(-d * 2.2));

    // paddles glow on the stone next to them, more so just after a hit
    float gl = exp(-pow((uv.x - 0.045) * aspect / 0.10, 2.0)) * exp(-pow((uv.y - pads.x) / 0.13, 2.0));
    float gr = exp(-pow((0.955 - uv.x) * aspect / 0.10, 2.0)) * exp(-pow((uv.y - pads.y) / 0.13, 2.0));
    light += shine * (gl * (0.45 + 1.6 * pads.z) + gr * (0.45 + 1.6 * pads.w));

    float rip = ring(r0, p) + ring(r1, p) + ring(r2, p) + ring(r3, p);
    light += rip * (0.4 + 1.8 * across);
    light += mix(flood.x, flood.y, red) * (0.25 + across);
    light += (picked < 0.0 ? 1.0 - red : red) * abs(picked) * (0.10 + 0.55 * across);

    vec3 col = ground * light;
    col += border * mix(vec3(0.35, 0.55, 1.0), vec3(1.0, 0.5, 0.3), 0.5) * (0.10 + 0.5 * rip + 0.35 * exp(-d * 5.0) * ball.z);
    vec3 tint = mix(vec3(0.25, 0.50, 1.0), vec3(1.0, 0.36, 0.14), ball.w);
    float tr = trail(p, t01.xy, t01.zw, 1.0) + trail(p, t01.zw, t23.xy, 0.86) + trail(p, t23.xy, t23.zw, 0.72) + trail(p, t23.zw, t45.xy, 0.58)
             + trail(p, t45.xy, t45.zw, 0.45) + trail(p, t45.zw, t67.xy, 0.32) + trail(p, t67.xy, t67.zw, 0.2);
    col += tint * min(tr, 1.3) * (0.35 + 0.65 * f.b) * 0.8 * ball.z;
    col *= 1.0 - 0.35 * pow(abs(uv.y - 0.5) * 2.0, 4.0);
    fragColor = vec4(col / (1.0 + 0.22 * col), 1.0) * qt_Opacity;
}
