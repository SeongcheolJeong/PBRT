# PBRT 기반 스펙트럼 레이트레이싱 시스템 구축 계획

## Executive Summary

이 계획의 핵심 결론은 간단하다. **PBRT v4에는 이미 `SpectralFilm`이 존재하므로, 31-band spectral radiance cube를 얻기 위해 렌더러의 광수송 적분기 자체를 대수술할 필요는 없다.** `Film "spectral"`을 사용하고 `nbuckets`를 31로 설정하면 픽셀당 스펙트럼 버킷을 직접 누적할 수 있다. 또한 출력 밴드 수(`nbuckets`)와 경로당 스펙트럼 샘플 수(`NSpectrumSamples`)는 서로 다른 개념이며, PBRT v4의 기본 `NSpectrumSamples`는 4다. 즉, **MVP 단계에서는 `NSpectrumSamples=4`를 유지한 채 31-band 출력만 먼저 구현**하는 것이 가장 실무적이다. citeturn11view0turn15view0turn17view1turn40search0

다만 **원본 `SpectralFilm`은 `VisibleSurface`를 사용하지 않기 때문에**, 노멀·알베도·위치·분산 같은 QA/디노이징/후처리용 보조 채널은 함께 얻지 못한다. 반대로 `GBufferFilm`은 이 보조 정보를 저장하지만 스펙트럼 버킷은 저장하지 않는다. 따라서 실무 배포형 아키텍처의 권장안은 **`SpectralFilm`을 기반으로 하되 `GBufferFilm` 기능을 합친 `SpectralGBufferFilm`을 새로 만드는 것**이다. 이 경우 적분기 변경은 거의 필요 없고, `film.h / film.cpp` 중심으로 해결 가능하다. citeturn16view0turn17view0turn17view1turn16view3turn30view1

31-band 정의는 **400–700 nm를 10 nm 간격의 중심 파장 31개**로 두는 구성이 가장 실용적이다. PBRT의 `SpectralFilm`은 버킷 중심을 `Lerp((i + 0.5) / nBuckets, lambdaMin, lambdaMax)`로 계산하므로, 중심을 정확히 `400, 410, ..., 700 nm`로 맞추려면 `nbuckets=31`, `lambdamin=395`, `lambdamax=705`로 두는 것이 가장 깔끔하다. 이 설정은 보고서 전체에서 권장 기본값으로 사용한다. citeturn11view0turn18view3turn35view2

산출물 포맷은 용도를 분리해야 한다. **프레임 단위 교환과 육안 QA는 spectral OpenEXR multi-channel**, **대량 학습·분산 저장·병렬 I/O는 Zarr**, **장면 자산과 재질 정의는 entity["organization","ASAM","standards body"] OpenMATERIAL**이 적합하다. OpenMATERIAL은 재질/자산 표준이지 radiance cube 저장 포맷은 아니므로, **OpenMATERIAL은 upstream asset/material registry**, **EXR/Zarr는 downstream cube container**로 쓰는 이원화가 맞다. citeturn38view2turn38view0turn38view1turn38view3turn38view4

재질 데이터는 우선순위를 분명히 둬야 한다. **광물·토양·식생·일반 재질의 광범위한 스펙트럼은 USGS와 ECOSTRESS**, **시점 의존 반사는 MERL과 NIST BRDF 계측**, **유리·금속의 n/k는 refractiveindex.info와 NIST 계측**, **ODD 우선순위와 클래스 빈도는 HSI-Drive, HyKo, Waymo, nuScenes**로 가져가는 조합이 가장 효율적이다. 단, 라이브러리 값만으로는 **젖은 노면, 노화된 차선, 오염 유리, 교통표지 sheeting, 실제 자동차 도장** 같은 자율주행 핵심 재질을 충분히 커버하지 못하므로 외주 측정을 예산에 반드시 포함해야 한다. citeturn36view0turn36view1turn36view2turn36view3turn36view4turn36view5turn37view0turn37view2turn36view6turn8search13

GPU는 선택적 가속 수단으로 보되, **현재 PBRT v4의 GPU 경로는 CUDA/OptiX 기반이며 사실상 entity["company","NVIDIA","gpu company"] GPU에 한정**된다고 보는 것이 맞다. 따라서 조직 차원의 표준 구축에서는 **CPU 경로를 기준선으로 확보하고, GPU는 가속 옵션으로 검증**해야 한다. 또한 센서 수준의 QE/게인/PRNU/DSNU/전자 노이즈는 PBRT 내부가 아니라 **EMVA 1288 기반 센서 후처리 단계**로 넘기는 것이 구조적으로 더 깔끔하다. 이 점은 Ansys Speos 계열 도구의 workflow와도 일치한다. citeturn40search0turn40search1turn39view0turn39view1

## 목표와 범위

본 시스템의 1차 목표 산출물은 다음 네 가지다.

| 항목 | 권장안 | 비고 |
|---|---|---|
| 주 산출물 | **31-band spectral radiance cube** | 기본형은 `[H, W, 31]`, 배치형은 `[N, H, W, 31]` |
| 프레임 교환 포맷 | **OpenEXR multi-channel** | 단일 프레임 QA, 합성 툴, 디버깅 친화적 |
| 대량 학습/저장 포맷 | **Zarr** | chunked ND-array, 병렬 I/O 친화적 |
| 자산/재질 포맷 | **OpenMATERIAL** | scene/material authoring 및 simulator asset registry |
| RGB 미리보기 | 선택적 포함 | `SpectralFilm`이 RGB도 함께 저장 가능 |

이 조합이 적합한 이유는 OpenEXR이 다채널 HDR 저장과 multi-part 구성을 지원하고, Zarr가 대형 N차원 배열의 chunked 저장과 분산 I/O를 중심에 둔 포맷이며, OpenMATERIAL이 자산 파일 `.xoma`, 매핑 파일 `.xomm`, 재질 파일 `.xomp`, LUT 파일 체계로 재질과 기하를 연결하기 때문이다. citeturn38view2turn38view0turn38view1turn38view3turn38view4

본 보고서의 명시적 가정은 아래와 같다.

| 가정 | 값 |
|---|---|
| 구현 언어 | C++17 |
| 렌더러 베이스 | PBRT v4 |
| 주 해상도 | 1920×1080 |
| 밴드 수 | 31 |
| 기본 파장 그리드 | **중심 파장 400–700 nm, 10 nm 간격** |
| PBRT 설정값 | `nbuckets=31`, `lambdamin=395`, `lambdamax=705` |
| 적분기 기본값 | CPU `volpath`, GPU는 `--gpu` / `--wavefront` 계열 |
| 기본 spp 목표군 | 256 / 512 / 1024 / 2048 |
| GPU 가속 가능성 | 선택적, 벤더 의존적이며 불확실성 존재 |
| 센서 물리 모델 | 후단 EMVA 1288 기반 후처리 가능 |
| 측정 장비 | 외주 가능 |

위 파장 그리드는 PBRT의 버킷 중심 계산 방식에 맞춘 것이다. `SpectralFilm`의 밴드 중심은 `lambdaMin`과 `lambdaMax` 사이의 균등 간격 중심점으로 정의되므로, 31개 중심을 정확히 400–700 nm에 놓으려면 395–705 nm를 사용해야 한다. 또한 `savefp16`의 기본값은 `true`이므로, 정량 radiance cube에는 **float32 저장**을 기본값으로 권장한다. PBRT는 FP16 저장 시 65504를 넘는 값을 clamp한다. citeturn11view0turn18view3turn35view2

권장 설정은 세 단계로 나누는 것이 좋다.

| 단계 | 목적 | 핵심 설정 |
|---|---|---|
| MVP | 엔드투엔드 파이프라인 검증 | 1920×1080, 31 bands, 256–512 spp, `NSpectrumSamples=4`, EXR float32 |
| Production | 대량 생성 | 1920×1080, 31 bands, 512–1024 spp, Zarr 병행, custom `SpectralGBufferFilm` |
| Reference QA | 물리 검증/수렴 기준 | 1920×1080, 31 bands, 1024–2048 spp, 독립 seed 반복, float32 EXR+Zarr |

가장 중요한 범위 결정은 이것이다. **31-band 출력이 필요하다고 해서 `NSpectrumSamples`를 31로 올릴 필요는 없다.** PBRT의 `NSpectrumSamples`는 경로당 스펙트럼 Monte Carlo 샘플 수이고, 출력 밴드는 `SpectralFilm`의 버킷 수다. 따라서 MVP에서는 `NSpectrumSamples=4`를 유지하고, 저조도/고채도 장면에서 band-wise noise가 문제가 될 때만 8 정도로 올리는 단계적 접근이 맞다. `SampledSpectrum`과 `SampledWavelengths`의 핵심 연산은 전반적으로 `NSpectrumSamples`에 대해 반복문을 돌기 때문에, 이 값을 크게 올리면 렌더 파이프라인 전체 비용이 증가한다. citeturn15view0turn14view3

## 아키텍처

PBRT의 실행 구조는 크게 **파싱 → 객체화 → 렌더링**의 세 단계로 나뉜다. 렌더 루프에서는 `Sampler`가 샘플을 만들고, `Camera`가 이를 광선으로 바꾸며, `Li()`가 radiance를 계산한 후, `Film::AddSample()`이 결과를 이미지 축적 버퍼에 넣는다. 즉, 스펙트럼 cube의 구조를 바꾸는 가장 자연스러운 지점은 적분기보다 **Film 계층**이다. citeturn41view0turn27view2

이 점 때문에 구현 옵션은 아래 세 가지로 정리된다.

| 옵션 | 구현 난이도 | 속도 | 스펙트럼 정확도 | 장점 | 단점 | 권장도 |
|---|---:|---:|---:|---|---|---:|
| 다중패스 | 낮음 | 매우 느림 | 높음 | 코드 변경 최소, 비교적 단순 | 31회 렌더 또는 다수 pass 필요, 운영비 큼 | 보조용 |
| PBRT 개조 | 중간 | 가장 좋음 | 높음 | in-situ 누적, 단일 pass, EXR/Zarr 직결 | `film.*` 중심 코드 작업 필요 | **최우선** |
| RGB + spectral reconstruction | 매우 낮음 | 매우 빠름 | 낮음~중간 | 빠른 프로토타입 | 재질/조명/센서 스펙트럴 fidelity 부족 | 비권장 |

왜 PBRT 개조가 최우선인가. 원본 PBRT v4는 이미 `SpectralFilm`을 제공하고, 픽셀마다 RGB와 spectral bucket을 함께 축적한다. 즉 “스펙트럼 이미지를 저장하는 렌더러”의 절반은 이미 구현되어 있다. 그리고 `SpectralFilm`은 스펙트럼 버킷을 **in-situ buffer**에 누적하므로, 다중패스처럼 31회 장면을 다시 풀지 않아도 된다. citeturn11view0turn17view1turn35view2

반면, 원본 `SpectralFilm`만으로는 실무 운영에서 부족한 점이 두 가지 있다. 첫째, `UsesVisibleSurface()`가 `false`이기 때문에 알베도/노멀/위치/UV를 얻지 못한다. 둘째, `GBufferFilm`처럼 variance 채널을 저장하지 않는다. 따라서 **생산형 설계는 `SpectralFilm` 기반 + G-buffer 혼합형**이어야 한다. 이 구조는 integrator 인터페이스는 유지하면서 Film만 치환하면 되므로, PBRT 원형을 크게 훼손하지 않는다. citeturn16view0turn16view3turn30view1

```mermaid
flowchart LR
    A[재질 DB<br/>USGS / ECOSTRESS / MERL / refractiveindex.info / NIST] --> B[Asset Authoring]
    B --> C[OpenMATERIAL<br/>xoma / xomm / xomp / LUT]
    C --> D[pbrt scene export]
    D --> E[Integrator<br/>volpath / wavefront]
    E --> F[Custom SpectralGBufferFilm]
    F --> G1[EXR multi-channel<br/>R,G,B,S0.* + aux]
    F --> G2[Zarr cube<br/>N,H,W,lambda]
    F --> G3[RGB preview]
    C --> H[Simulator asset registry]
    G1 --> I[QA / Viewer]
    G2 --> J[Dataset pipeline / ML / batch analytics]
```

출력 포맷 전략도 아키텍처의 일부로 봐야 한다. **OpenEXR은 프레임 교환 포맷**, **Zarr는 학습/배치 포맷**, **OpenMATERIAL은 재질/자산 포맷**이다. OpenEXR은 multi-channel과 multi-part를 지원하므로, 스펙트럼과 보조 채널을 하나의 파일에 담을 수 있다. 다만 PBRT 원본은 JCGT spectral layout을 따르는 `S0.<lambda>` 채널명을 사용하되 단일 이미지 채널 벡터 방식으로 저장하므로, random-access와 대량 처리를 중시하면 Zarr가 더 낫다. OpenMATERIAL은 기하 파일과 재질 매핑을 표준화하므로 장면 authoring과 simulator 연동에 적합하다. citeturn38view2turn38view0turn38view1turn38view3

## 구현 세부사항

핵심 설계 원칙은 **“적분기는 건드리지 말고 Film을 확장하라”**이다. 실제로 `RayIntegrator::EvaluatePixelSample()`과 wavefront 경로는 모두 마지막에 `Film::AddSample()`로 radiance를 넘긴다. 따라서 spectral cube 저장 방식, band metadata, auxiliary channels, Zarr sink는 대부분 `film.h / film.cpp`와 일부 image utility 계층에서 처리할 수 있다. citeturn27view2turn28view0

또 한 가지 중요한 점이 있다. **`PixelSensor`는 RGB preview용이고, spectral bucket 누적은 원래의 `SampledSpectrum L`에서 직접 수행된다.** 따라서 radiance cube의 물리값을 얻기 위해 `PixelSensor`를 꼭 바꿔야 하는 것은 아니다. `PixelSensor` 수정은 카메라별 RGB preview fidelity를 높일 때만 필요하다. 센서 QE, 게인, 노이즈, PRNU/DSNU, dark current 같은 요소는 후단 EMVA 1288 기반 sensor model로 넘기는 편이 더 바람직하다. citeturn17view0turn17view1turn39view0turn39view1

구현 대상 파일과 함수는 아래처럼 정리할 수 있다.

| 파일 | 클래스/함수 | 작업 |
|---|---|---|
| `src/pbrt/util/spectrum.h` | `NSpectrumSamples` | 기본 4 유지, 선택적 8-build variant 추가 |
| `src/pbrt/film.h` | `SpectralFilm`, 신규 `SpectralGBufferFilm` | `UsesVisibleSurface=true`, auxiliary fields 추가 |
| `src/pbrt/film.cpp` | `AddSample`, `GetImage`, `WriteImage`, `Create` | 31-band 누적, EXR channel schema, float32 기본화, Zarr export 훅 |
| `src/pbrt/cpu/integrators.cpp` | `RayIntegrator::EvaluatePixelSample` | 기본은 무수정, 테스트용 hook만 최소 추가 |
| `src/pbrt/wavefront/film.cpp` | `WavefrontPathIntegrator::UpdateFilm` | custom film parity 검증 |
| `src/pbrt/util/image.*` | image metadata 경로 | spectral header / channel metadata 보강 |
| 신규 `src/pbrt/util/zarr_writer.*` | Zarr writer | chunked ND-array 저장 |
| 신규 `src/pbrt/tests/*` | regression / physics tests | bucket center, flat spectrum, CPU/GPU parity |

아래 스니펫은 원본 `SpectralFilm`의 구조를 유지하면서 `VisibleSurface`를 함께 받는 **하이브리드 필름**의 최소 골격을 보여준다. 원본 `SpectralFilm`이 uniform wavelength sampling과 bucket accumulation을 이미 구현하고 있으므로, 핵심은 여기에 G-buffer 저장만 덧붙이는 것이다. citeturn16view0turn17view1turn30view1

```cpp
// sketch: src/pbrt/film.h
class SpectralGBufferFilm : public FilmBase {
public:
    PBRT_CPU_GPU bool UsesVisibleSurface() const { return true; }

    PBRT_CPU_GPU
    SampledWavelengths SampleWavelengths(Float u) const {
        return SampledWavelengths::SampleUniform(u, lambdaMin, lambdaMax);
    }

    PBRT_CPU_GPU
    void AddSample(Point2i pFilm,
                   SampledSpectrum L,
                   const SampledWavelengths& lambda,
                   const VisibleSurface* vs,
                   Float weight) {
        Pixel& pixel = pixels[pFilm];

        // 1) RGB preview path: keep original behavior
        RGB rgb = sensor->ToSensorRGB(L, lambda);
        for (int c = 0; c < 3; ++c)
            pixel.rgbSum[c] += weight * rgb[c];
        pixel.rgbWeightSum += weight;

        // 2) Spectral cube path: accumulate original sampled spectrum
        SampledSpectrum Lw = L;
        Lw *= weight * CIE_Y_integral;
        for (int i = 0; i < NSpectrumSamples; ++i) {
            int b = LambdaToBucket(lambda[i]);
            pixel.bucketSums[b] += Lw[i];
            pixel.weightSums[b] += weight;
        }

        // 3) Auxiliary channels for denoising / QA / material alignment
        if (vs && *vs) {
            pixel.pSum  += weight * vs->p;
            pixel.nSum  += weight * vs->n;
            pixel.nsSum += weight * vs->ns;
            pixel.uvSum += weight * vs->uv;
            // optional: albedo, dzdx/dzdy, per-band variance accumulators
        }
    }
};
```

EXR 다채널 출력은 PBRT가 이미 사용 중인 `Image` 인터페이스를 그대로 활용하는 편이 가장 안전하다. 원본 `SpectralFilm`은 `R,G,B` 뒤에 `S0.<lambda>` 채널을 붙인다. 이를 그대로 유지하면서 auxiliary channels를 추가하면 OpenEXR 기반의 가시화와 디버깅이 매우 쉬워진다. citeturn18view3turn35view2turn38view2

```cpp
// sketch: src/pbrt/film.cpp
Image SpectralGBufferFilm::GetImage(ImageMetadata* metadata, Float splatScale) {
    PixelFormat fmt = PixelFormat::Float; // quantitative output: prefer float32
    std::vector<std::string> channels = {"R", "G", "B"};

    for (int i = 0; i < nBuckets; ++i) {
        float centerNm = Lerp((i + 0.5f) / nBuckets, lambdaMin, lambdaMax);
        std::string lambda = StringPrintf("%.3fnm", centerNm);
        std::replace(lambda.begin(), lambda.end(), '.', ','); // spectral EXR layout
        channels.push_back("S0." + lambda);
    }

    // optional gbuffer / QA channels
    channels.insert(channels.end(), {
        "Albedo.R","Albedo.G","Albedo.B",
        "N.X","N.Y","N.Z",
        "P.X","P.Y","P.Z"
    });

    Image image(fmt, Point2i(pixelBounds.Diagonal()), channels);

    ParallelFor2D(pixelBounds, [&](Point2i p) {
        const Pixel& pixel = pixels[p];
        Point2i o = p - pixelBounds.pMin;

        RGB rgb = GetPixelRGB(p, splatScale);
        image.SetChannels(o, {rgb[0], rgb[1], rgb[2]});

        for (int b = 0; b < nBuckets; ++b) {
            float v = 0.f;
            if (pixel.weightSums[b] > 0)
                v = pixel.bucketSums[b] / pixel.weightSums[b];
            image.SetChannel(o, 3 + b, v);
        }

        // set auxiliary channels here...
    });

    return image;
}
```

실제 scene 설정은 아래처럼 두면 된다. 이 경우 중심 파장은 400–700 nm로 정렬된다.

```pbrt
Film "spectral"
    "string filename" "frame_000001.exr"
    "integer xresolution" [1920]
    "integer yresolution" [1080]
    "integer nbuckets" [31]
    "float lambdamin" [395]
    "float lambdamax" [705]
    "bool savefp16" [false]

Sampler "sobol" "integer pixelsamples" [512]
Integrator "volpath"
```

Zarr의 권장 레이아웃은 실무적으로 두 가지다. 프레임 단위 파일이면 `(Y, X, Lambda)`, 배치 저장이면 `(Frame, Y, X, Lambda)`가 가장 다루기 쉽다. 추천 chunk는 `Frame` 축을 1로 두고 `(1, 256, 256, 31)` 또는 `(1, 512, 512, 31)`다. Zarr는 배열 shape, dtype, chunk shape, codec을 metadata document에 명시하며, chunk 단위 병렬 I/O를 기본 전제로 설계되어 있으므로 학습 데이터셋 운영에 적합하다. citeturn38view0turn38view1

구현 체크리스트는 아래 순서로 수행하는 것이 좋다.

- `SpectralFilm`만으로 **31-band EXR**을 먼저 성공시킨다.
- `savefp16=false`와 `lambdamin=395`, `lambdamax=705`를 기본값으로 굳힌다.
- `SpectralGBufferFilm`을 추가해 **노멀/알베도/위치/UV**를 함께 저장한다.
- EXR와 병행해 **Zarr writer**를 붙인다.
- OpenMATERIAL sidecar 또는 asset manifest에 **material ID ↔ radiance frame** 연결 규칙을 정의한다.
- `NSpectrumSamples=4`와 `8` 두 build variant를 만들어 band noise와 처리시간을 비교한다.
- CPU `volpath`, CPU `--wavefront`, GPU `--gpu`에 대해 parity test를 만든다.

권장 테스트 케이스는 아래 정도면 충분하다.

| 테스트 | 목적 |
|---|---|
| Flat white Lambertian under flat SPD | band flatness / bucket normalization 검증 |
| Narrow-band emitter | 인접 버킷 bleed 및 중심 파장 매핑 검증 |
| BK7 / 금속 sphere scene | n/k 및 dispersive material sanity check |
| Asphalt / road-mark / concrete tile scene | 자율주행 핵심 재질 간 분리도 확인 |
| 동일 seed CPU vs GPU | numerical parity 범위 측정 |
| EXR ↔ Zarr roundtrip | 저장 포맷 무손실성 확인 |

## 데이터 파이프라인

재질 DB는 “폭넓은 반사 스펙트럼”과 “시점 의존 BRDF”, “광학 상수 n/k”, “실측 보정치”를 분리해서 모아야 한다. 하나의 DB로는 부족하다. **USGS**는 광물·토양·식물·인공재료를 매우 넓은 파장 범위로 제공하고, **ECOSTRESS**는 재질 검색성과 범용 스펙트럼 라이브러리 측면에서 강하다. **MERL**은 100개 재질의 조밀한 BRDF를 제공하고, **refractiveindex.info**는 n/k 데이터 허브 역할을 하며, **NIST**는 SI-traceable reflectance/transmittance 및 BRDF 측정/교정의 기준점 역할을 한다. citeturn36view0turn36view1turn36view2turn36view3turn36view4turn36view5

요청하신 우선순위 관점에서 정리하면 아래 매핑이 가장 실용적이다.

| 재질 유형 | 추천 DB | 부족한 부분 | 추천 측정 방법 |
|---|---|---|---|
| 아스팔트, 콘크리트, 석재, 토양 | USGS, ECOSTRESS | 젖은 상태, 노화, 오염, 거칠기 변화 | field/lab spectroradiometer, integrating sphere |
| 식생, 잔디, 나무, 흙길 | USGS, ECOSTRESS | 계절/수분/조도 의존성 | leaf clip + field spectra, 계절별 반복 측정 |
| 금속, 도장 금속, 차체 페인트 | refractiveindex.info, MERL, NIST | 자동차 도장의 다층 코팅, weathering | gonio-BRDF, ellipsometry, 도장 샘플 외주 |
| 유리, 헤드램프 플라스틱, 윈드실드 | refractiveindex.info, NIST | laminated glass, tint, contamination | spectral transmittance/reflectance, angle sweep |
| 도로 표지판, 차선, 반사 시트 | NIST 중심, 외주 측정 필수 | retroreflection, wet/night behavior | goniospectrophotometer, retroreflective protocol |
| 검은 고무, 타이어, 플라스틱 내장재 | ECOSTRESS, USGS, 외주 | low-reflectance noise, 제조사 편차 | sphere-based reflectance + replicate samples |
| 시점 의존 재질 일반 | MERL, NIST | 실제 도로 재질 적용성 | BRDF fitting + material class prior |
| 센서 QE/노이즈 | EMVA 1288, Ansys Speos sensor flow | 실센서별 제조 편차 | EMVA characterization, datasheet/QE import |

이 표의 근거는 각 라이브러리의 범위 차이에서 나온다. USGS는 0.2–200 µm 범위의 laboratory, field, airborne spectra를 포함한다. ECOSTRESS는 광범위한 재질 검색 라이브러리다. MERL은 100개 재질의 densely measured BRDF를 제공한다. refractiveindex.info는 광학 상수 DB이지만 정확도 보증은 하지 않으므로 검증용 실측이 병행되어야 한다. NIST는 250–2500 nm reflectance/transmittance scale과 BRDF 계측 능력을 제공한다. citeturn36view0turn36view1turn36view2turn36view3turn36view4turn36view5

자율주행용 ODD 우선순위는 스펙트럼 DB가 아니라 **데이터셋 priors**에서 가져와야 한다. HSI-Drive는 25-band VNIR snapshot camera로 다양한 계절·시간대·날씨·도로 유형을 포함하고, 라벨 역시 road, road marks, vegetation, painted metal, concrete, unpainted metal, glass/transparent plastic 등 **재질 기반 클래스**를 중심으로 구성되어 있다. HyKo 역시 400–1000 nm 범위를 다루며 moving-vehicle hyperspectral dataset으로 material labels를 제공한다. Waymo와 nuScenes는 스펙트럼 데이터셋이 아니지만, 대규모 자율주행 장면 priors와 클래스/시나리오 우선순위를 잡는 데 유용하다. 따라서 **ODD prior → 재질 우선순위 → 측정 발주 순서**로 파이프라인을 짜는 것이 맞다. citeturn37view0turn37view1turn37view2turn36view6turn8search13

측정 프로토콜은 최소한 다음 메타데이터를 남겨야 한다. **파장 그리드, 장비 응답 함수, 입사·관측 각도, 편광 여부, 조명 SPD, 온도/습도, 반복 측정 횟수, uncertainty, 샘플 사진, 샘플 상태(건조/젖음/오염/노화)**다. OpenMATERIAL은 재질 파일 안에 wavelength/temperature/humidity 의존 LUT URI를 연결할 수 있으므로, 실측 메타데이터를 표준 자산 체계로 묶기에 적합하다. citeturn38view3turn38view4

OpenMATERIAL 연동은 다음처럼 생각하면 된다. geometry는 `.gltf/.fbx/.usd`, asset는 `.xoma`, material mapping은 `.xomm`, 재질 정의는 `.xomp`, 파장 의존 LUT는 별도 파일로 둔다. 이때 radiance cube 자체를 OpenMATERIAL에 넣는 것이 아니라, **OpenMATERIAL material ID와 렌더 결과의 material/instance provenance를 연결**하는 방식이 맞다. citeturn38view3

```json
{
  "$schema": "OpenMATERIAL material schema",
  "name": "asphalt_wet_v1",
  "description": "wet weathered road asphalt",
  "opticalProperties": { "uri": "lut/asphalt_wet_optical.xompt" },
  "brdf": { "uri": "lut/asphalt_wet_brdf.xompt" },
  "metadata": {
    "source": "measured",
    "wavelengthRangeNm": [395, 705],
    "temperatureC": 20
  }
}
```

리샘플링은 반드시 **master grid → render grid**로 단방향 표준화해야 한다. 권장 방식은 내부 보관용 master grid를 더 촘촘하게 두고, 렌더 입력으로는 31-band grid에 resample하는 것이다. 이때 보간법만 저장하지 말고, **원본 resolution, resampling residual, uncertainty band**도 같이 저장해야 한다. 그렇지 않으면 later-stage model debugging 때 “라이브러리 노이즈인지 렌더 노이즈인지” 분리할 수 없다. 이 부분은 특히 refractiveindex.info처럼 출처가 광범위한 허브형 DB를 쓸 때 중요하다. citeturn36view3turn36view4

## 성능과 검증과 운영

성능 계획은 **측정치**와 **계획 추정치**를 분리해 보는 것이 맞다. PBRT 공식 자료는 GPU 경로가 CPU보다 훨씬 빠르며, GPU chemin은 CUDA/OptiX 기반의 wavefront path에 해당한다고 설명한다. 또한 Ada 아키텍처는 Ampere 대비 ray-triangle intersection throughput 2배를 명시한다. 따라서 아래 표는 **공식 PBRT 구조 + Ada 공식 특성에 기반한 프로젝트 계획 추정치**로 해석해야 한다. published benchmark가 아니라 staffing/infra 산정용 수치다. citeturn40search1turn40search0turn26search0turn25search0

| 해상도 | spp | RTX 4090 계획 추정 | 32-core CPU 계획 추정 | 8-core CPU 계획 추정 | 비고 |
|---|---:|---:|---:|---:|---|
| 1920×1080 | 256 | 20–26초 | 약 307초 | 약 1,380초 | MVP smoke test |
| 1920×1080 | 512 | 41–52초 | 약 615초 | 약 2,761초 | 실사용 하한 |
| 1920×1080 | 1024 | 82–105초 | 약 1,230초 | 약 5,522초 | 권장 production |
| 1920×1080 | 2048 | 163–210초 | 약 2,460초 | 약 11,044초 | reference QA |
| 1920×1080 | 1024 × 31 passes | 42–54분 | 약 10.6시간 | 약 47.6시간 | multi-pass 방식 |

가정은 세 가지다. 첫째, 시간은 해상도와 spp에 대해 1차 비례한다. 둘째, `NSpectrumSamples=4`를 유지한다. 셋째, 4090 열은 PBRT의 이전 high-end GPU baseline 대비 Ada 세대의 RT 개선을 반영한 **planning band**다. 실제 장면에서 volumetric scattering, displacement, alpha geometry, material complexity, memory pressure 정도에 따라 오차가 커질 수 있다. 따라서 운영 계획은 반드시 **scene anchor benchmark 3종**을 먼저 만든 후 확정해야 한다. citeturn26search0turn40search1

```mermaid
xychart-beta
    title "1920×1080 / 1024 spp 상대 시간"
    x-axis ["RTX4090(mid)", "32-core CPU", "8-core CPU"]
    y-axis "seconds" 0 --> 6000
    bar [93, 1230, 5522]
```

메모리와 저장량도 무시하면 안 된다. PBRT 원본 `SpectralFilm`은 pixel당 `bucketSums`, `weightSums`, `bucketSplats`를 모두 잡기 때문에, 31 band에서는 **spectral buffer만 대략 744 bytes/pixel**이 추가된다. 1920×1080이면 spectral buffer만 약 **1.54 GB(약 1.44 GiB)** 수준이다. 출력 파일도 31-band float32 EXR/Zarr는 RGB 포함 시 프레임당 약 **282 MB raw**, float16이면 약 **141 MB raw** 규모다. 1만 프레임이면 압축 전 기준으로 대략 **1.4–2.8 TB**를 본다. 이는 곧 “다중패스보다 in-situ buffer가 빠르지만, 메모리와 저장 설계는 반드시 Zarr 중심으로 가야 한다”는 뜻이다. citeturn17view3turn35view2turn38view0turn38view1

검증은 세 층으로 나눠야 한다.

| 검증 층 | 검증 대상 | 방법 |
|---|---|---|
| 물리 검증 | radiance/bucket/재질 응답 | flat patch, narrow-band light, n/k sphere scene |
| 수치 검증 | noise/variance/convergence | seed 반복, band-wise CoV, RMSE, spectral angle |
| 데이터셋 검증 | driving scene realism | HSI-Drive/HyKo class 분리도, 클래스별 signature 비교 |

가장 좋은 **scene-anchor**는 세트로 운영하는 것이다.  
첫째, **spectral calibration scene**: flat Lambertian patches와 known SPD 조명.  
둘째, **optics scene**: glass/metal sphere array와 grazing-angle panel.  
셋째, **driving material board scene**: asphalt, road mark, concrete, painted metal, unpainted metal, glass, vegetation.  
넷째, **mini driving street scene**: 실제 ODD와 비슷한 camera height와 태양 고도.  
이렇게 해야 스펙트럼 축, 재질 축, 장면 축을 각각 분리해서 디버깅할 수 있다. HSI-Drive가 재질 기반 라벨을 제공하므로, 최소한 클래스 separability 및 도로 재질 signature 비교의 참조점으로 쓰기 좋다. citeturn37view0turn37view1turn37view2

noise/variance 측정은 RGB와 다르게 가야 한다. built-in `GBufferFilm`은 RGB variance를 저장하지만 `SpectralFilm`은 per-band variance 채널이 없다. 따라서 production 구현에서는 최소한 **band-wise second moment** 또는 **independent-seed repeat**를 넣어야 한다. 추천 지표는 다음과 같다.

- band별 RMSE / relative RMSE
- ROI 내부 coefficient of variation
- spectral angle mapper
- RGB collapse 후 ΔE sanity check
- CPU vs GPU band-wise relative error
- seed 간 분산 감소율 대 spp 곡선

운영 측면에서는 세 가지가 중요하다.  
첫째, **LOD**: 먼 거리 자산은 micro-BRDF를 단순화하고, 실측 BRDF 대신 class-level 대표 LUT를 사용한다.  
둘째, **parallelization**: 프레임 병렬화가 1순위, 장면 내부 타일 병렬화가 2순위다. Zarr는 프레임/타일 단위 저장에 적합하다.  
셋째, **denoising**: PBRT 내장 OptiX denoiser는 RGB/deep image 중심이므로 spectral cube에는 직접 쓰지 말고, 하이브리드 film에서 나온 albedo/normal을 사용해 PCA-domain 또는 band-group external denoising을 검토하는 편이 안전하다. PBRT 내장 denoiser는 RGB 품질 향상용으로만 제한하는 것이 좋다. citeturn12search2turn40search1

## 일정과 인력과 예산

현실적인 일정은 **약 6개월**이다. 핵심은 “MVP를 먼저 닫고, 그 위에 Hybrid film과 데이터 파이프라인을 올린다”는 순서다.

```mermaid
gantt
    title PBRT 스펙트럼 시스템 구축 타임라인
    dateFormat  YYYY-MM-DD
    section 코어 렌더
    SpectralFilm 31-band 설정 및 EXR 검증    :a1, 2026-05-01, 21d
    SpectralGBufferFilm 구현                 :a2, after a1, 28d
    CPU / wavefront / GPU parity test        :a3, after a2, 21d
    section 데이터
    재질 DB 수집 및 canonical schema         :b1, 2026-05-10, 35d
    OpenMATERIAL 연동 및 asset registry      :b2, after b1, 28d
    외주 측정 샘플 정의 및 발주              :b3, 2026-06-15, 42d
    section 운영
    Zarr batch pipeline / QC dashboard       :c1, 2026-07-01, 35d
    Anchor scene / HSI-Drive 비교 검증       :c2, after c1, 28d
    대량 생성 시범 운영                      :c3, after c2, 21d
```

필요 인력은 아래 최소 구성으로 충분하다.

| 역할 | 인원 | 핵심 역량 | 투입 시기 |
|---|---:|---|---|
| 렌더링 엔지니어 | 1 | C++, PBRT internals, OpenEXR | 전 기간 |
| 데이터/파이프라인 엔지니어 | 1 | Python/C++, Zarr, batch infra | 중반 이후 |
| 재질/광학 엔지니어 | 0.5–1 | BRDF, n/k, 계측 해석 | 초중반 집중 |
| QA/툴 엔지니어 | 0.5 | regression, viewer, dashboard | 중후반 |
| 외주 계측 파트너 | 필요 시 | spectro/gonio measurement | 병행 |

리스크와 완화책은 명확하다.

| 리스크 | 영향 | 완화책 |
|---|---|---|
| `SpectralFilm`만으로 auxiliary 채널 부재 | 디노이징/QA 취약 | `SpectralGBufferFilm` 우선 구현 |
| `NSpectrumSamples` 상향 욕구 | 렌더 비용 급증 | 4→8 단계적 A/B test |
| GPU 벤더 종속성 | 운영 환경 제한 | CPU baseline 확보, GPU는 가속 옵션 |
| 라이브러리 재질과 실제 도로 재질 괴리 | domain gap | 외주 측정 예산 사전 반영 |
| float16 저장 유혹 | 정량 분석 오류 | radiance cube는 float32 기본 |
| OpenMATERIAL 도입 범위 과대 | 일정 지연 | geometry/material registry에 한정 |

예산은 조직 단가에 크게 좌우되므로 **planning-grade assumption**으로 제시한다.

| 예산 항목 | 가정 | 예상 범위 |
|---|---|---:|
| 개발 인건비 | 2.5–3.0 FTE, 6개월 | **2.5억–4.5억원** |
| HW | 4090급 1–2대, CPU 32-core 1대, 저장장치 포함 | **1,500만–4,000만원** |
| 저장/운영 | 20–100TB NAS/object storage, 백업 포함 | **1,000만–4,000만원** |
| 측정 외주 | 재질군 10–30종, BRDF/스펙트럼 혼합 | **3,000만–1.5억원** |
| 총합 | 범위형 계획 예산 | **약 4억–6.8억원** |

이 예산 범위는 “코드 개발 + 기본 장비 + 제한적 외주 측정”을 포함한 값이다. 외주에서 retroreflective sheeting, multilayer car paint, wet-road BRDF까지 깊게 들어가면 상단을 넘길 수 있다. 반대로 라이브러리 의존도를 높이면 하단에 가까워진다. NIST 계측 서비스가 실제 비용·노동·시간 기반으로 가격이 정해진다고 밝히는 점을 보면, 측정 예산은 처음부터 고정가가 아니라 **범위형 reserve**로 잡는 것이 맞다. citeturn36view4

최종 권고는 한 줄로 요약된다. **이 프로젝트의 정답은 “31-pass 좁은 협대역 렌더”가 아니라, PBRT v4의 기존 `SpectralFilm`을 발판으로 한 `SpectralGBufferFilm + EXR/Zarr + OpenMATERIAL` 스택이다.** 이 경로가 구현 리스크와 성능, 운영성, QA 가능성의 균형이 가장 좋다. `NSpectrumSamples`는 기본 4로 시작하고, 필요한 경우에만 올리며, 센서 물리는 후단 EMVA/Ansys 계열로 분리하는 것이 가장 실무적이다. citeturn11view0turn15view0turn17view1turn39view0turn39view1turn38view3