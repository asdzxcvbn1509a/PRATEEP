// PRATEEP — additive glow for revealed paths, light beams, halos and portals.
// Fades with mesh V (bottom→top) when _FadeV > 0, and brightens toward silhouettes with fresnel.
Shader "Prateep/Hologram"
{
    Properties
    {
        [HDR] _Color ("Color", Color) = (0.5,1.5,1.4,1)
        _MainTex ("Pattern (optional)", 2D) = "white" {}
        _FresnelPower ("Fresnel Power", Range(0,8)) = 2
        _FresnelBoost ("Fresnel Boost", Range(0,4)) = 1
        _ScanDensity ("Scan Lines per Unit", Float) = 0
        _ScanSpeed ("Scan Speed", Float) = 1
        _FadeV ("Fade along V (beams)", Range(0,1)) = 0
        _Pulse ("Pulse Amount", Range(0,1)) = 0.15
        _Base ("Base Glow", Range(0,1)) = 0.25
        _PatternGain ("Pattern Gain", Range(0,4)) = 0.6
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" "RenderPipeline"="UniversalPipeline" "IgnoreProjector"="True" }
        Blend One One
        ZWrite Off
        Cull Off

        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                half4 _Color;
                half _FresnelPower, _FresnelBoost, _ScanDensity, _ScanSpeed, _FadeV, _Pulse, _Base, _PatternGain;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float2 uv : TEXCOORD2;
                half fogFactor : TEXCOORD3;
            };

            Varyings vert (Attributes v)
            {
                Varyings o;
                o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.fogFactor = ComputeFogFactor(o.positionCS.z);
                return o;
            }

            half4 frag (Varyings i) : SV_Target
            {
                float3 n = normalize(i.normalWS);
                float3 v = normalize(GetWorldSpaceViewDir(i.positionWS));
                half fres = pow(1.0h - abs(dot(n, v)), _FresnelPower) * _FresnelBoost;
                half4 tex = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.uv);
                half pattern = tex.r * tex.a;
                half scan = _ScanDensity > 0 ? 0.65h + 0.35h * sin((i.positionWS.y * _ScanDensity - _Time.y * _ScanSpeed) * 6.2831) : 1.0h;
                half pulse = 1.0h - _Pulse + _Pulse * (0.5h + 0.5h * sin(_Time.y * 2.2));
                half fade = lerp(1.0h, saturate(1.0h - i.uv.y), _FadeV);
                half3 col = _Color.rgb * (pattern * _PatternGain + fres + _Base) * scan * pulse * fade;
                col *= ComputeFogIntensity(i.fogFactor);
                return half4(col, 1.0h);
            }
            ENDHLSL
        }
    }
    FallBack Off
}
