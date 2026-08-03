/*{
    "CATEGORIES": [
        "Generator",
        "Noise"
    ],
    "DESCRIPTION": "Gabor/Phasor noise following a Perlin flow field - creates flowing oriented stripe patterns",
    "INPUTS": [
        {
            "LABEL": "Frequency",
            "NAME": "frequency",
            "TYPE": "float",
            "DEFAULT": 1.2,
            "MIN": 0.2,
            "MAX": 3.0
        },
        {
            "LABEL": "Flow Speed",
            "NAME": "flowSpeed",
            "TYPE": "float",
            "DEFAULT": 0.2,
            "MIN": 0.0,
            "MAX": 1.0
        },
        {
            "LABEL": "Flow Scale",
            "NAME": "flowScale",
            "TYPE": "float",
            "DEFAULT": 3.0,
            "MIN": 0.5,
            "MAX": 10.0
        },
        {
            "LABEL": "Gabor Animation",
            "NAME": "gaborAnim",
            "TYPE": "float",
            "DEFAULT": 0.0,
            "MIN": 0.0,
            "MAX": 2.0
        },
        {
            "LABEL": "Filter Width",
            "NAME": "filterWidth",
            "TYPE": "float",
            "DEFAULT": 12.0,
            "MIN": 4.0,
            "MAX": 20.0
        },
        {
            "LABEL": "Field Mode",
            "NAME": "fieldMode",
            "TYPE": "long",
            "DEFAULT": 0,
            "VALUES": [0, 1, 2],
            "LABELS": ["Tangent", "Normal", "Alternate"]
        },
        {
            "LABEL": "Alternate Rate",
            "NAME": "altRate",
            "TYPE": "float",
            "DEFAULT": 3.8,
            "MIN": 1.0,
            "MAX": 10.0
        },
        {
            "LABEL": "Show Flow",
            "NAME": "showFlow",
            "TYPE": "float",
            "DEFAULT": 0.0,
            "MIN": 0.0,
            "MAX": 0.5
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
        }
    ],
    "ISFVSN": "2"
}
*/

// Gabor/Phasor noise along a Perlin flow field
// Based on FabriceNeyret2's Shadertoy: https://shadertoy.com/view/3tKGWR

#define PI 3.14159
#define N 25  // Sampling grid size (NxN)

#define CS(a) vec2(cos(a), sin(a))
#define hash2(p) fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453)
#define cmul(A,B) (mat2(A, -(A).y, (A).x) * (B))

// --- Perlin noise by Inigo Quilez
vec3 hash(vec3 p) {
    p *= mat3(127.1, 311.7, -53.7,
              269.5, 183.3, 77.1,
              -301.7, 27.3, 215.3);
    return 2.0 * fract(sin(p) * 43758.5453123) - 1.0;
}

float noise(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    vec3 u = f * f * (3.0 - 2.0 * f);

    return 2.0 * mix(
        mix(mix(dot(hash(i + vec3(0, 0, 0)), f - vec3(0, 0, 0)),
                dot(hash(i + vec3(1, 0, 0)), f - vec3(1, 0, 0)), u.x),
            mix(dot(hash(i + vec3(0, 1, 0)), f - vec3(0, 1, 0)),
                dot(hash(i + vec3(1, 1, 0)), f - vec3(1, 1, 0)), u.x), u.y),
        mix(mix(dot(hash(i + vec3(0, 0, 1)), f - vec3(0, 0, 1)),
                dot(hash(i + vec3(1, 0, 1)), f - vec3(1, 0, 1)), u.x),
            mix(dot(hash(i + vec3(0, 1, 1)), f - vec3(0, 1, 1)),
                dot(hash(i + vec3(1, 1, 1)), f - vec3(1, 1, 1)), u.x), u.y), u.z);
}

float turb(vec2 U, float t) {
    float f = 0.0, q = 1.0, s = 0.0;
    float m = 2.0;
    for (int i = 0; i < 2; i++) {
        U -= t * vec2(0.6, 0.2);
        f += q * noise(vec3(U, t));
        s += q;
        q /= 2.0;
        U *= m;
        t *= 1.71;
    }
    return f / s;
}

// === Gabor noise =============
vec2 Gabor(vec2 U, vec2 V, float W, float F, float TG) {
    vec2 s = vec2(0);
    float T = 0.0;

    for (int j = 0; j < N; j++) {
        for (int i = 0; i < N; i++) {
            vec2 P = vec2(float(i), float(j)) - W;
            vec2 v = CS(2.0 * PI * hash2(U + P) - F * dot(P, V) + TG);
            float K = 0.5 + 0.5 * cos(PI * min(1.0, length(P) / W));
            s += v * K;
            T += K;
        }
    }
    return s / T;
}

void main() {
    vec2 R = RENDERSIZE.xy;
    vec2 U = gl_FragCoord.xy / R.y;

    // Apply position offset
    U -= vec2(posX, posY) + vec2(0.5 * R.x / R.y, 0.5);

    float TF = flowSpeed * TIME;
    float TG = gaborAnim * TIME;
    float W = filterWidth;

    // Generate flow field
    float eps = 1e-3;
    float n = turb(flowScale * U, TF);

    // Flow = curl of stream function
    vec2 V = vec2(
        turb(flowScale * U + vec2(0, -eps), TF) - turb(flowScale * U + vec2(0, eps), TF),
        turb(flowScale * U + vec2(eps, 0), TF) - turb(flowScale * U + vec2(-eps, 0), TF)
    ) / eps;
    V /= R.y;

    // Normalize to direction only
    V = normalize(V);

    // Field mode selection
    bool useNormal = false;
    if (fieldMode == 1) {
        useNormal = true;
    } else if (fieldMode == 2) {
        useNormal = fract(TIME / altRate) > 0.5;
    }

    if (useNormal) {
        V = vec2(-V.y, V.x);
    }

    // Compute Gabor/Phasor noise
    vec2 s = Gabor(gl_FragCoord.xy - 0.5 * R, V, W, frequency, TG);
    float pattern = 0.5 + 0.5 * normalize(s).x;

    // Optional flow visualization
    vec3 flowVis = showFlow * vec3(max(0.0, n), 0.0, max(0.0, -n));

    // Apply color
    vec3 grayscale = vec3(pattern);
    vec3 tinted = pattern * tintColor.rgb;
    vec3 col = mix(grayscale, tinted, colorAmount) + flowVis;

    gl_FragColor = vec4(col, 1.0);
}
