/*{
    "CATEGORIES": [
        "Automatically Converted",
        "Shadertoy"
    ],
    "DESCRIPTION": "Automatically converted from https://www.shadertoy.com/view/WdBXDh by FabriceNeyret2.  Sum of polar angle relative to point distrib. Right: * random sign.\n= perturbation field of [url]https://shadertoy.com/view/3slXDf[/url], ( borrowed from [url]https://shadertoy.com/view/tdsSzs[/url] and [url]https://www.shadertoy.com/view/4t3SWN[/url]  ).",
    "IMPORTED": {
    },
    "INPUTS": [
        {
            "LABEL": "something",
            "NAME": "something",
            "TYPE": "float"
        },
        {
            "LABEL": "frequency",
            "MAX": 3,
            "NAME": "frequency",
            "TYPE": "float"
        },
        {
            "LABEL": "another",
            "MAX": 20,
            "MIN": 0,
            "NAME": "another",
            "TYPE": "float"
        }
    ],
    "ISFVSN": "1"
}
*/


// variant of https://shadertoy.com/view/3slXDf

// simplified from skaplun's "AFC Ajax" https://shadertoy.com/view/tdsSzs
// borrowing diviaki's "fingerprint" https://www.shadertoy.com/view/4t3SWN

#define hash(p) (-1. + 2.* fract(sin( (p) * vec3(63.31,395.467,1) ) *43141.59265) )

void main() {

    vec2 R = RENDERSIZE.xy,
         V = ( 2.*gl_FragCoord.xy - R ) / R.y,
         U = 45.* frequency * vec2( abs(V.x) - .5*R.x/R.y, V.y  );
    
    float a = 0., s = 1.;
    for(float i=0.; i<100.; i++){
        vec3 h = 30.*hash(i)+another;
      h.xy *=  mat2(cos( h.z/1e2*TIME + vec4(0,33,11,0))+(something*2.)); // https://www.shadertoy.com/view/XlsyWX
        if (V.x>0.) s = sign(h.z);
    	a += s * atan(U.x-h.x, U.y-h.y);  + .05*h.z*TIME;
    }
  // --- fingertips
  gl_FragColor = vec4( .5+.5*sin( 3.14*length(U) +a ) );
    
  // --- display perturbating field
   //gl_FragColor = ( .6 + .6 * cos( a + vec4(0,23,21,0)  ) ); // https://www.shadertoy.com/view/ll2cDc
}
