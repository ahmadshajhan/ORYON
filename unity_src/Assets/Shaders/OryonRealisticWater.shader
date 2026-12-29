Shader "Oryon/RealisticWater"
{
    Properties
    {
        _ShallowColor ("Shallow Color", Color) = (0.09, 0.38, 0.34, 0.56)
        _DeepColor ("Deep Color", Color) = (0.02, 0.14, 0.22, 0.88)
        _SkyReflectColor ("Sky Reflection", Color) = (0.48, 0.62, 0.82, 1.0)
        _FoamColor ("Shore Foam", Color) = (0.86, 0.94, 0.92, 0.68)
        _SunColor ("Sun Specular", Color) = (1.0, 0.84, 0.56, 1.0)
        _WaveSpeed ("Wave Speed", Float) = 0.28
        _WaveScale ("Wave Scale", Float) = 2.6
        _WaveStrength ("Wave Strength", Float) = 0.18
        _FresnelPower ("Fresnel Power", Float) = 3.2
        _EdgeFade ("Edge Fade Width", Float) = 0.16
    }

    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" }
        LOD 200
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Cull Off

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float2 uv : TEXCOORD1;
            };

            CBUFFER_START(UnityPerMaterial)
                half4 _ShallowColor;
                half4 _DeepColor;
                half4 _SkyReflectColor;
                half4 _FoamColor;
                half4 _SunColor;
                float _WaveSpeed;
                float _WaveScale;
                float _WaveStrength;
                float _FresnelPower;
                float _EdgeFade;
            CBUFFER_END

            float hash21(float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float vnoise(float2 p)
            {
                float2 i = floor(p);
                float2 f = frac(p);
                f = f * f * (3.0 - 2.0 * f);
                float a = hash21(i);
                float b = hash21(i + float2(1.0, 0.0));
                float c = hash21(i + float2(0.0, 1.0));
                float d = hash21(i + float2(1.0, 1.0));
                return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
            }

            float waterHeight(float2 wp, float t)
            {
                float h1 = vnoise(wp * _WaveScale + float2(t * 0.42, t * 0.25));
                float h2 = vnoise(wp * (_WaveScale * 1.9) - float2(t * 0.31, -t * 0.38));
                float h3 = sin(wp.x * 3.8 + t * 1.7) * cos(wp.y * 3.2 - t * 1.3) * 0.14;
                return (h1 * 0.52 + h2 * 0.34 + h3);
            }

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                float3 ws = TransformObjectToWorld(IN.positionOS.xyz);
                float t = _Time.y * _WaveSpeed;
                float w = (waterHeight(ws.xz * 0.5, t) - 0.45) * 0.035;
                ws.y += w;
                OUT.positionWS = ws;
                OUT.positionHCS = TransformWorldToHClip(ws);
                OUT.uv = IN.uv;
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                float2 wp = IN.positionWS.xz;
                float t = _Time.y * _WaveSpeed;
                float e = 0.08;
                float hC = waterHeight(wp, t);
                float hX = waterHeight(wp + float2(e, 0.0), t);
                float hZ = waterHeight(wp + float2(0.0, e), t);
                float3 normalWS = normalize(float3((hC - hX) * _WaveStrength * 8.0, 1.0, (hC - hZ) * _WaveStrength * 8.0));

                float3 viewDir = normalize(_WorldSpaceCameraPos - IN.positionWS);
                float NdotV = saturate(dot(normalWS, viewDir));
                float fresnel = pow(1.0 - NdotV, _FresnelPower);

                // Radial pond depth (UV centered 0.5, 0.5 -> 0 center deep, 1 shore shallow)
                float radial = length((IN.uv - 0.5) * 2.0);
                float depthMask = saturate((1.0 - radial) / max(0.05, _EdgeFade + 0.38));

                // Animated shore foam ring right near water edge
                float rippleEdge = radial + (hC - 0.45) * 0.09;
                float foam = smoothstep(0.76, 0.90, rippleEdge) * (1.0 - smoothstep(0.95, 1.03, rippleEdge));
                float softAlphaEdge = 1.0 - smoothstep(0.90, 1.02, radial);

                // Subtle caustic shimmer in shallow water
                float caustic = smoothstep(0.58, 0.85, vnoise(wp * 4.5 + float2(t * 0.6, -t * 0.5))) * 0.14 * depthMask;

                half3 waterBase = lerp(_ShallowColor.rgb, _DeepColor.rgb, depthMask);
                waterBase += caustic * half3(0.55, 0.82, 0.72);

                // Fresnel sky & tree twilight reflection
                half3 refl = _SkyReflectColor.rgb * (0.72 + 0.28 * hC);
                half3 col = lerp(waterBase, refl, saturate(fresnel * 0.88 + 0.10));

                // Crisp moving sun/moon/fire specular glints!
                Light mainLight = GetMainLight();
                float3 L = normalize(mainLight.direction);
                float3 H = normalize(L + viewDir);
                float spec = pow(saturate(dot(normalWS, H)), 140.0) * 1.45;
                float specBroad = pow(saturate(dot(normalWS, H)), 24.0) * 0.22;
                col += (spec + specBroad) * _SunColor.rgb * mainLight.color;

                // Soft foam highlight
                col = lerp(col, _FoamColor.rgb, foam * _FoamColor.a);

                float alpha = lerp(_ShallowColor.a, _DeepColor.a, depthMask);
                alpha = saturate(max(alpha, fresnel * 0.72 + foam * 0.35)) * softAlphaEdge;
                return half4(col, alpha);
            }
            ENDHLSL
        }
    }
    FallBack "Transparent/Diffuse"
}
