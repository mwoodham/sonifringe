/*{
    "CATEGORIES": [
        "Generator",
        "Noise"
    ],
    "DESCRIPTION": "Gabor noise interference with opposing phase shifts. Left side coherent, right side randomized.",
    "INPUTS": [
        {
            "LABEL": "Scale",
            "NAME": "frequency",
            "TYPE": "float",
            "DEFAULT": 0.5,
            "MIN": 0.1,
            "MAX": 3.0
        },
        {
            "LABEL": "Matrix Warp",
            "NAME": "something",
            "TYPE": "float",
            "DEFAULT": 0.5,
            "MIN": -1.0,
            "MAX": 1.0
        },
        {
            "LABEL": "Point Offset",
            "NAME": "another",
            "TYPE": "float",
            "DEFAULT": 10.0,
            "MIN": 0.0,
            "MAX": 20.0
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
            "LABEL": "Time Scale",
            "NAME": "timeScale",
            "TYPE": "float",
            "DEFAULT": 1.0,
            "MIN": 0.0,
            "MAX": 4.0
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

// Gabor noise / reaction-diffusion-like pattern
// Based on FabriceNeyret2's Shadertoy: https://shadertoy.com/view/WdBXDh

#define hash(p) (-1. + 2.* fract(sin( (p) * vec3(63.31,395.467,1) ) *43141.59265) )

void main() {

    vec2 R = RENDERSIZE.xy,
         V = ( 2.*gl_FragCoord.xy - R ) / R.y,
         U = 45.* frequency * vec2( abs(V.x) - .5*R.x/R.y, V.y  );

    float t = TIME * timeScale;
    float a = 0., s = 1.;
    for(float i=0.; i<100.; i++){
        vec3 h = 30.*hash(i)+another;
        h.xy *= mat2(cos( h.z/1e2*t + vec4(0,33,11,0))+(something*2.));
        if (V.x>0.) s = sign(h.z);
        a += s * atan(U.x-h.x, U.y-h.y);
    }

    // Pattern with sharpness control
    // sharpness > 1 = thinner white bands (more negative space)
    // sharpness < 1 = thicker white bands
    float pattern = .5+.5*sin( bandDensity*length(U) +a );
    pattern = pow(pattern, sharpness);

    // Color mixing
    vec3 grayscale = vec3(pattern);
    vec3 tinted = pattern * tintColor.rgb;
    vec3 finalColor = mix(grayscale, tinted, colorAmount);

    // Match original's alpha behavior (pattern value, not 1.0)
    gl_FragColor = vec4(finalColor, pattern);
}
