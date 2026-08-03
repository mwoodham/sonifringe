/*{
    "CATEGORIES": [
        "Generator",
        "Noise"
    ],
    "DESCRIPTION": "Gabor noise interference pattern with opposing phase shifts. Left side shows coherent pattern, right side has randomized phase.",
    "INPUTS": [
        {
            "LABEL": "Scale",
            "NAME": "scale",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.1,
            "MAX": 3.0
        },
        {
            "LABEL": "Rotation Speed",
            "NAME": "rotationSpeed",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.0,
            "MAX": 5.0
        },
        {
            "LABEL": "Match Speeds",
            "NAME": "matchSpeeds",
            "TYPE": "bool",
            "DEFAULT": true
        },
        {
            "LABEL": "Point Spread",
            "NAME": "pointSpread",
            "TYPE": "float",
            "DEFAULT": 30.0,
            "MIN": 5.0,
            "MAX": 80.0
        },
        {
            "LABEL": "Band Density",
            "NAME": "bandDensity",
            "TYPE": "float",
            "DEFAULT": 3.14,
            "MIN": 0.5,
            "MAX": 12.0
        },
        {
            "LABEL": "Mirror Position",
            "NAME": "mirrorPos",
            "TYPE": "float",
            "DEFAULT": 0.5,
            "MIN": 0.0,
            "MAX": 1.0
        },
        {
            "LABEL": "Time Scale",
            "NAME": "timeScale",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.0,
            "MAX": 4.0
        },
        {
            "LABEL": "Sharpness",
            "NAME": "sharpness",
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
            "LABEL": "Invert Sides",
            "NAME": "invertSides",
            "TYPE": "bool",
            "DEFAULT": false
        }
    ],
    "ISFVSN": "2"
}
*/

// Gabor noise / reaction-diffusion-like pattern
// Based on FabriceNeyret2's Shadertoy: https://shadertoy.com/view/WdBXDh

#define hash(p) (-1. + 2.* fract(sin( (p) * vec3(63.31,395.467,1) ) *43141.59265) )

// Secondary hash for uncorrelated random sign (breaks speed correlation)
float hash2(float p) {
    return -1.0 + 2.0 * fract(sin(p * 127.1) * 43758.5453);
}

void main() {
    vec2 R = RENDERSIZE.xy;
    vec2 V = ( 2.*gl_FragCoord.xy - R ) / R.y;

    // Scale and mirror - original used .5*R.x/R.y for center mirror
    float mirrorX = mirrorPos * R.x/R.y;
    vec2 U = 45.0 * scale * vec2( abs(V.x) - mirrorX, V.y );

    float t = TIME * timeScale;
    float a = 0.;
    float s = 1.;

    for(float i=0.; i<100.; i++){
        vec3 h = pointSpread * hash(i);

        // Original's non-standard matrix transformation
        // This creates the sharp, high-contrast look
        // cos(angle + vec4(0,33,11,0)) produces phase-shifted cosines
        float baseAngle = h.z * 0.01 * rotationSpeed * t;
        h.xy *= mat2(cos( baseAngle + vec4(0,33,11,0) ));

        // Right side uses random sign
        bool rightSide = invertSides ? (V.x < 0.) : (V.x > 0.);
        if (rightSide) {
            // matchSpeeds: use uncorrelated random for sign to break the
            // correlation between rotation direction and contribution sign
            if (matchSpeeds) {
                s = sign(hash2(i));
            } else {
                s = sign(h.z);  // original behavior - right side appears faster
            }
        }

        a += s * atan(U.x-h.x, U.y-h.y);
    }

    // Fingerprint pattern with sharpness control
    // sharpness > 1 = thinner white bands (more negative space)
    // sharpness < 1 = thicker white bands
    float pattern = 0.5 + 0.5 * sin( bandDensity * length(U) + a );
    pattern = pow(pattern, sharpness);

    // Color
    vec3 grayscale = vec3(pattern);
    vec3 tinted = pattern * tintColor.rgb;
    vec3 finalColor = mix(grayscale, tinted, colorAmount);

    gl_FragColor = vec4(finalColor, 1.0);
}
