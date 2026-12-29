Shader "Oryon/OceanWater"
{
    Properties
    {
        _DeepColor ("Deep Ocean Color", Color) = (0.015, 0.11, 0.22, 1.0)
        _ShallowColor ("Turquoise Coastal Color", Color) = (0.06, 0.36, 0.48, 1.0)
        _SkyColor ("Sky Horizon Reflection", Color) = (0.50, 0.68, 0.88, 1.0)
        _FoamColor ("Surf & Whitecap Foam", Color) = (0.90, 0.96, 1.0, 1.0)
        _SunColor ("Sun Glitter Color", Color) = (1.0, 0.88, 0.62, 1.0)
        _WaveSpeed ("Wave Speed", Float) = 0.55
        _WaveScale ("Wave Scale", Float) = 0.16
        _WaveHeight ("Vertex Swell Height", Float) = 0.24
        _NormalStrength ("Ripple Normal Strength", Float) = 0.62
        _ShoreZ ("Shoreline World Z", Float) = -10.7
        _ShoreWidth ("Shore Foam Width", Float) = 18.0
    }

    SubShader
    {
        Tags { "Queue"="Geometry" "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        LOD 250

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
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
                float fogCoord : TEXCOORD1;
            };

            CBUFFER_START(UnityPerMaterial)
                half4 _DeepColor;
                half4 _ShallowColor;
                half4 _SkyColor;
                half4 _FoamColor;
                half4 _SunColor;
                float _WaveSpeed;
                float _WaveScale;
                float _WaveHeight;
                float _NormalStrength;
                float _ShoreZ;
                float _ShoreWidth;
            CBUFFER_END

            float hash21(float2 p)
            {
                p = frac(p * float2(127.1, 311.7));
                p += dot(p, p + 34.23);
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

            // Layered directional ocean swells (Gerstner-inspired non-periodic wave field)
            float oceanWave(float2 wp, float t)
            {
                float s1 = sin(wp.x * 0.14 + wp.y * 0.22 + t * 1.4) * 0.35;
                float s2 = sin(-wp.x * 0.19 + wp.y * 0.13 + t * 1.05 + 1.7) * 0.25;
                float n1 = vnoise(wp * _WaveScale + float2(t * 0.38, -t * 0.22)) * 0.55;
                float n2 = vnoise(wp * (_WaveScale * 2.35) + float2(-t * 0.44, t * 0.31)) * 0.32;
                float n3 = vnoise(wp * (_WaveScale * 5.20) + float2(t * 0.62, t * 0.52)) * 0.18;
                return s1 + s2 + n1 + n2 + n3;
            }

            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                float3 ws = TransformObjectToWorld(IN.positionOS.xyz);
                float t = _Time.y * _WaveSpeed;
                ws.y += (oceanWave(ws.xz, t) - 0.52) * _WaveHeight;
                OUT.positionWS = ws;
                OUT.positionHCS = TransformWorldToHClip(ws);
                OUT.fogCoord = ComputeFogFactor(OUT.positionHCS.z);
                return OUT;
            }

            half4 frag(Varyings IN) : SV_Target
            {
                float2 wp = IN.positionWS.xz;
                float t = _Time.y * _WaveSpeed;
                float e = 0.22;
                float hC = oceanWave(wp, t);
                float hX = oceanWave(wp + float2(e, 0.0), t);
                float hZ = oceanWave(wp + float2(0.0, e), t);
                float3 N = normalize(float3((hC - hX) * _NormalStrength * 3.8, 1.0, (hC - hZ) * _NormalStrength * 3.8));

                float3 V = normalize(_WorldSpaceCameraPos - IN.positionWS);
                float NdotV = saturate(dot(N, V));
                float fresnel = pow(1.0 - NdotV, 3.6);

                // Coastal turquoise shallow gradient near _ShoreZ
                float distShore = abs(IN.positionWS.z - _ShoreZ);
                float shallowMask = saturate(1.0 - distShore / max(1.0, _ShoreWidth));
                float crest = smoothstep(0.95, 1.48, hC);

                // Animated lapping shoreline surf lines (moving softly toward shore!)
                float surfWave = sin(distShore * 1.15 + t * 2.6 + vnoise(wp * 0.28) * 2.8);
                float shoreFoam = smoothstep(0.72, 0.96, surfWave) * shallowMask * 0.78;
                float edgeLine = saturate(1.0 - distShore / 1.8) * (0.55 + 0.45 * vnoise(wp * 1.4 + t));
                float whiteCaps = crest * smoothstep(0.55, 0.85, vnoise(wp * 1.2 + float2(t, -t))) * 0.48;
                float totalFoam = saturate(shoreFoam + edgeLine * 0.65 + whiteCaps);

                // Subtle sunlit subsurface scattering at wave crests
                half3 baseCol = lerp(_DeepColor.rgb, _ShallowColor.rgb, saturate(shallowMask * 0.78 + crest * 0.35));
                baseCol += half3(0.04, 0.14, 0.18) * crest;

                // Sky reflection weighted by physical Fresnel
                half3 skyRefl = _SkyColor.rgb * (0.72 + 0.32 * hC);
                half3 col = lerp(baseCol, skyRefl, saturate(fresnel * 0.85 + 0.08));

                // Blazing sun specular glitter dancing over micro-ripples
                Light mainLight = GetMainLight();
                float3 L = normalize(mainLight.direction);
                float3 H = normalize(L + V);
                float specSharp = pow(saturate(dot(N, H)), 240.0) * 2.2;
                float specGlow  = pow(saturate(dot(N, H)), 32.0) * 0.28;
                col += (specSharp + specGlow) * _SunColor.rgb * mainLight.color;

                // Crisp ocean foam & shoreline surf
                col = lerp(col, _FoamColor.rgb, totalFoam * _FoamColor.a);

                // Atmospheric horizon fog blend (zero hard sea edge!)
                col = MixFog(col, IN.fogCoord);
                return half4(col, 1.0);
            }
            ENDHLSL
        }
    }
    FallBack "Universal Render Pipeline/Lit"
}
