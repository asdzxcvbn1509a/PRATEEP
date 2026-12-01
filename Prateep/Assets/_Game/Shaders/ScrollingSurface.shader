// PRATEEP — surface for water, lava and flowing energy.
// The class script ScrollingUVs.cs scrolls "_MainTex" with Material.SetTextureOffset, which writes
// _MainTex_ST. URP's Lit shader samples _BaseMap instead, so the class script would do nothing there.
// This shader samples _MainTex through _MainTex_ST, so ScrollingUVs drives it unchanged.
Shader "Prateep/ScrollingSurface"
{
    Properties
    {
        _MainTex ("Main Texture (scrolled by ScrollingUVs)", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
        _DetailTex ("Detail Texture", 2D) = "gray" {}
        _DetailScale ("Detail Scale", Float) = 1.7
        _DetailScroll ("Detail Scroll (xy units/sec)", Vector) = (-0.025, 0.018, 0, 0)
        _DetailStrength ("Detail Strength", Range(0,1)) = 0.6
        _Smoothness ("Smoothness", Range(0,1)) = 0.85
        _SpecColor2 ("Specular Color", Color) = (1,1,1,1)
        _FresnelColor ("Fresnel (sky) Color", Color) = (0.8,0.9,1,1)
        _FresnelPower ("Fresnel Power", Float) = 4
        [HDR] _EmissionColor ("Emission", Color) = (0,0,0,0)
        _EmissionFromTex ("Emission follows texture", Range(0,1)) = 0
        _WaveAmp ("Vertex Wave Amplitude", Float) = 0.04
        _WaveFreq ("Vertex Wave Frequency", Float) = 0.6
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        LOD 200

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fog

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_MainTex);   SAMPLER(sampler_MainTex);
            TEXTURE2D(_DetailTex); SAMPLER(sampler_DetailTex);

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                float4 _DetailTex_ST;
                half4 _Color;
                float _DetailScale;
                float4 _DetailScroll;
                half _DetailStrength;
                half _Smoothness;
                half4 _SpecColor2;
                half4 _FresnelColor;
                half _FresnelPower;
                half4 _EmissionColor;
                half _EmissionFromTex;
                float _WaveAmp;
                float _WaveFreq;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS   : NORMAL;
                float2 uv         : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS   : TEXCOORD1;
                float2 uv         : TEXCOORD2;
                float2 uvDetail   : TEXCOORD3;
                half   fogFactor  : TEXCOORD4;
            };

            Varyings vert (Attributes v)
            {
                Varyings o;
                float3 posWS = TransformObjectToWorld(v.positionOS.xyz);
                float t = _Time.y * _WaveFreq;
                posWS.y += (sin(posWS.x * 0.35 + t * 2.1) + cos(posWS.z * 0.27 + t * 1.6)) * _WaveAmp;
                o.positionWS = posWS;
                o.positionCS = TransformWorldToHClip(posWS);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.uvDetail = v.uv * _DetailScale + _Time.y * _DetailScroll.xy;
                o.fogFactor = ComputeFogFactor(o.positionCS.z);
                return o;
            }

            half4 frag (Varyings i) : SV_Target
            {
                half4 tex = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.uv);
                half4 det = SAMPLE_TEXTURE2D(_DetailTex, sampler_DetailTex, i.uvDetail);
                half3 baseCol = tex.rgb * _Color.rgb;
                baseCol *= lerp(1.0h, det.rgb * 2.0h, _DetailStrength);

                float3 n = normalize(i.normalWS);
                float3 v = normalize(GetWorldSpaceViewDir(i.positionWS));
                Light mainLight = GetMainLight(TransformWorldToShadowCoord(i.positionWS));
                half atten = mainLight.shadowAttenuation * mainLight.distanceAttenuation;
                half ndl = saturate(dot(n, mainLight.direction));
                half3 diffuse = baseCol * (mainLight.color * ndl * atten + SampleSH(n));

                float3 h = normalize(mainLight.direction + v);
                half specPow = exp2(10.0h * _Smoothness + 1.0h);
                half spec = pow(saturate(dot(n, h)), specPow) * _Smoothness * atten;
                half fres = pow(1.0h - saturate(dot(n, v)), _FresnelPower);

                half3 col = diffuse + spec * _SpecColor2.rgb * mainLight.color + fres * _FresnelColor.rgb;
                col += _EmissionColor.rgb * lerp(1.0h, baseCol, _EmissionFromTex);
                col = MixFog(col, i.fogFactor);
                return half4(col, 1.0h);
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings { float4 positionCS : SV_POSITION; };
            Varyings vert (Attributes v) { Varyings o; o.positionCS = TransformObjectToHClip(v.positionOS.xyz); return o; }
            half frag (Varyings i) : SV_Target { return 0; }
            ENDHLSL
        }
    }
    FallBack Off
}
