/*{
    "CATEGORIES": [
        "Generator",
        "Noise"
    ],
    "DESCRIPTION": "Scattered Gabor blobs creating organic interference patterns",
    "INPUTS": [
        {
            "LABEL": "Frequency",
            "NAME": "frequency",
            "TYPE": "float",
            "DEFAULT": 15.0,
            "MIN": 2.0,
            "MAX": 50.0
        },
        {
            "LABEL": "Blob Count",
            "NAME": "blobCount",
            "TYPE": "float",
            "DEFAULT": 100.0,
            "MIN": 10.0,
            "MAX": 200.0
        },
        {
            "LABEL": "Blob Size",
            "NAME": "blobSize",
            "TYPE": "float",
            "DEFAULT": 0.22,
            "MIN": 0.05,
            "MAX": 0.5
        },
        {
            "LABEL": "Directionality",
            "NAME": "directionality",
            "TYPE": "float",
            "DEFAULT": 0.0,
            "MIN": -0.5,
            "MAX": 1.0
        },
        {
            "LABEL": "Animation Speed",
            "NAME": "animSpeed",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.0,
            "MAX": 4.0
        },
        {
            "LABEL": "Position X",
            "NAME": "posX",
            "TYPE": "float",
            "DEFAULT": 0.0,
            "MIN": -1.0,
            "MAX": 1.0
        },
        {
            "LABEL": "Position Y",
            "NAME": "posY",
            "TYPE": "float",
            "DEFAULT": 0.0,
            "MIN": -1.0,
            "MAX": 1.0
        },
        {
            "LABEL": "Zoom",
            "NAME": "zoom",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.5,
            "MAX": 3.0
        },
        {
            "LABEL": "Brightness",
            "NAME": "brightness",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.5,
            "MAX": 3.0
        },
        {
            "LABEL": "Tint Color",
            "NAME": "tintColor",
            "TYPE": "color",
            "DEFAULT": [1.0, 1.0, 1.0, 1.0]
        },
        {
            "LABEL": "Color Amount",
            "NAME": "colorAmount",
            "TYPE": "float",
            "DEFAULT": 0.0,
            "MIN": 0.0,
            "MAX": 1.0
        },
        {
            "LABEL": "Color Variation",
            "NAME": "colorVariation",
            "TYPE": "float",
            "DEFAULT": 0.0,
            "MIN": 0.0,
            "MAX": 1.0
        }
    ],
    "ISFVSN": "2"
}
*/

// Scattered Gabor blobs
// Based on FabriceNeyret2's Shadertoy: https://shadertoy.com/view/XsBGDc

#define M_PI 3.14159265358979

// Procedural random - replaces texture-based randomness
float hash(float n) {
    return fract(sin(n) * 43758.5453123);
}

float hash2(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

vec3 hashColor(float n) {
    return vec3(
        hash(n * 1.0),
        hash(n * 2.3),
        hash(n * 3.7)
    );
}

float gauss(float x, float size) {
    return exp(-(x * x) / (size * size));
}

float gabor(vec2 pos, vec2 dir, float size, float t) {
    float g = gauss(pos.x, size) * gauss(pos.y, size);
    float s = 0.5 * sin(dot(pos, dir) * 2.0 * M_PI - t);
    return g * s;
}

void main() {
    vec2 R = RENDERSIZE.xy;
    vec2 uv = gl_FragCoord.xy / R.y;

    // Apply position and zoom
    uv = (uv - vec2(0.5 * R.x / R.y, 0.5)) / zoom;
    uv -= vec2(posX, posY);
    uv += vec2(0.5 * R.x / R.y, 0.5);

    float t = 10.0 * animSpeed * TIME;
    int NB = int(blobCount);

    vec3 col = vec3(0.0);
    float mono = 0.0;

    for (int i = 0; i < 200; i++) {
        if (i >= NB) break;

        float fi = float(i);

        // Procedural random positions and directions
        vec2 pos = vec2(1.5 * hash(fi * 1.1), hash(fi * 2.2));
        vec2 dir = (1.0 + directionality) * vec2(hash(fi * 3.3), hash(fi * 4.4)) - directionality;

        float g = gabor(uv - pos, frequency * dir, blobSize, t);

        // Accumulate monochrome
        mono += g;

        // Accumulate with color variation
        vec3 blobColor = mix(vec3(1.0), hashColor(fi), colorVariation);
        col += g * blobColor;
    }

    // Apply brightness
    mono *= brightness;
    col *= brightness;

    // Mix between grayscale and tinted
    vec3 grayscale = vec3(mono);
    vec3 tinted = mix(grayscale, col * tintColor.rgb, colorAmount);

    gl_FragColor = vec4(tinted, 1.0);
}
