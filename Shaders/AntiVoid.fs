/*
{
    "CATEGORIES": [
        "Generator",
        "Pattern"
    ],
    "DESCRIPTION": "XOR circle grid with radial pulsing - hypnotic void pattern",
    "INPUTS": [
        {
            "LABEL": "Speed",
            "NAME": "speed",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.0,
            "MAX": 4.0
        },
        {
            "LABEL": "Zoom",
            "NAME": "zoom",
            "TYPE": "float",
            "DEFAULT": 15.0,
            "MIN": 2.0,
            "MAX": 40.0
        },
        {
            "LABEL": "Angle",
            "NAME": "angle",
            "TYPE": "float",
            "DEFAULT": 0.78,
            "MIN": 0.0,
            "MAX": 6.28319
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
            "LABEL": "Blur",
            "NAME": "blur",
            "TYPE": "float",
            "DEFAULT": 0.7,
            "MIN": 0.1,
            "MAX": 1.0
        },
        {
            "LABEL": "Pulse Min",
            "NAME": "pulseMin",
            "TYPE": "float",
            "DEFAULT": 0.3,
            "MIN": 0.0,
            "MAX": 1.0
        },
        {
            "LABEL": "Pulse Max",
            "NAME": "pulseMax",
            "TYPE": "float",
            "DEFAULT": 1.5,
            "MIN": 0.5,
            "MAX": 3.0
        },
        {
            "LABEL": "Wave Scale",
            "NAME": "waveScale",
            "TYPE": "float",
            "DEFAULT": 0.3,
            "MIN": 0.05,
            "MAX": 1.0
        },
        {
            "LABEL": "Invert",
            "NAME": "invert",
            "TYPE": "bool",
            "DEFAULT": false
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

// XOR blending function
float Xor(float a, float b) {
    return a * (1.0 - b) + b * (1.0 - a);
}

void main() {
    // Centered UV with position offset
    vec2 uv = (gl_FragCoord.xy - 0.5 * RENDERSIZE.xy) / RENDERSIZE.y;
    uv -= vec2(posX, posY);

    // Rotation
    float s = sin(angle);
    float c = cos(angle);
    uv *= mat2(c, -s, s, c);

    // Scale
    uv *= zoom;

    // Grid coordinates
    vec2 gv = fract(uv) - 0.5;
    vec2 id = floor(uv);

    float m = 0.0;
    float t = TIME * speed;

    // Sample 3x3 neighborhood for smooth XOR blending
    for (float y = -1.0; y <= 1.0; y++) {
        for (float x = -1.0; x <= 1.0; x++) {
            vec2 offs = vec2(x, y);
            float d = length(gv - offs);

            // Distance from center controls wave phase
            float dist = length(id + offs) * waveScale;

            // Pulsing radius
            float r = mix(pulseMin, pulseMax, sin(dist - t) * 0.5 + 0.5);

            m = Xor(m, smoothstep(r, r * blur, d));
        }
    }

    // Invert if requested
    if (invert) m = 1.0 - m;

    // Apply color
    vec3 grayscale = vec3(m);
    vec3 tinted = m * tintColor.rgb;
    vec3 col = mix(grayscale, tinted, colorAmount);

    gl_FragColor = vec4(col, 1.0);
}
