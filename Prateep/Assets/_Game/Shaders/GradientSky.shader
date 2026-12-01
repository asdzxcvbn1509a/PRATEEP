// PRATEEP — procedural sky: three-colour gradient, sun disc + glow, optional moon and twinkling stars.
Shader "Prateep/GradientSky"
{
    Properties
    {
        _TopColor ("Zenith", Color) = (0.42,0.66,0.86,1)
        _HorizonColor ("Horizon", Color) = (0.97,0.78,0.66,1)
        _BottomColor ("Below horizon", Color) = (0.80,0.70,0.66,1)
        _HorizonHeight ("Horizon Offset", Range(-0.5,0.5)) = 0.0
        _HorizonSoftness ("Horizon Softness", Range(0.01,2)) = 0.45
        _SunDir ("Sun Direction (world, toward sun)", Vector) = (0.3,0.2,0.9,0)
        [HDR] _SunColor ("Sun Color", Color) = (4,3,2,1)
        _SunSize ("Sun Size", Range(0.0001,0.1)) = 0.012
        _SunGlow ("Sun Glow", Range(0,4)) = 1.0
        _MoonDir ("Moon Direction", Vector) = (-0.4,0.45,0.8,0)
        [HDR] _MoonColor ("Moon Color", Color) = (0,0,0,1)
        _MoonSize ("Moon Size", Range(0.0001,0.1)) = 0.01
        _StarDensity ("Star Density", Range(0,1)) = 0
        _StarBrightness ("Star Brightness", Range(0,20)) = 4
    }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" "RenderPipeline"="UniversalPipeline" }
        Cull Off ZWrite Off

        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _TopColor, _HorizonColor, _BottomColor;
                half _HorizonHeight, _HorizonSoftness;
                float4 _SunDir; half4 _SunColor; half _SunSize, _SunGlow;
                float4 _MoonDir; half4 _MoonColor; half _MoonSize;
                half _StarDensity, _StarBrightness;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings { float4 positionCS : SV_POSITION; float3 dir : TEXCOORD0; };

            Varyings vert (Attributes v)
            {
                Varyings o;
                o.positionCS = TransformObjectToHClip(v.positionOS.xyz);
                o.dir = v.positionOS.xyz;
                return o;
            }

            float hash31(float3 p)
            {
                p = frac(p * 0.3183099 + 0.1);
                p *= 17.0;
                return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
            }

            half disc(float3 d, float3 target, half size, half glow, out half glowOut)
            {
                float c = dot(d, normalize(target));
                float ang = acos(clamp(c, -1, 1));
                glowOut = glow * pow(saturate(c), 64.0) + glow * 0.35 * pow(saturate(c), 6.0);
                return smoothstep(size, size * 0.6, ang);
            }

            half4 frag (Varyings i) : SV_Target
            {
                float3 d = normalize(i.dir);
                float h = d.y - _HorizonHeight;
                half up = saturate(pow(saturate(h / _HorizonSoftness), 0.6));
                half down = saturate(-h / (_HorizonSoftness * 0.6));
                half3 col = lerp(_HorizonColor.rgb, _TopColor.rgb, up);
                col = lerp(col, _BottomColor.rgb, down);

                half sunGlow;
                half sun = disc(d, _SunDir.xyz, _SunSize, _SunGlow, sunGlow);
                col += _SunColor.rgb * (sun + sunGlow * 0.15);

                half moonGlow;
                half moon = disc(d, _MoonDir.xyz, _MoonSize, 0.4, moonGlow);
                col += _MoonColor.rgb * (moon + moonGlow * 0.08);

                if (_StarDensity > 0)
                {
                    float3 cell = floor(d * 140.0);
                    float r = hash31(cell);
                    float twinkle = 0.6 + 0.4 * sin(_Time.y * (1.5 + r * 3.0) + r * 40.0);
                    float star = step(1.0 - _StarDensity * 0.08, r) * saturate(d.y * 3.0);
                    float3 local = frac(d * 140.0) - 0.5;
                    star *= saturate(1.0 - length(local) * 2.6);
                    col += star * twinkle * _StarBrightness * half3(1.0, 0.95, 0.88);
                }
                return half4(col, 1.0);
            }
            ENDHLSL
        }
    }
    FallBack Off
}
