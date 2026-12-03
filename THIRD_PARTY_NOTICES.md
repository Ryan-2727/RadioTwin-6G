# Third-party notices

RadioTwin-6G's MIT license applies to its project code. Dependencies are installed from their package registries and retain their upstream terms. Versions are specified in `frontend/package-lock.json`, `backend/requirements.txt` and `backend/requirements-rt.txt`. See the installed packages for their full notices, including dependencies bundled in wheels.

| Component | Role | Upstream license |
| --- | --- | --- |
| React and React DOM | Workstation state and interface | [MIT](https://github.com/react/react/blob/main/LICENSE) |
| Three.js | 3D rendering and camera controls | [MIT](https://github.com/mrdoob/three.js/blob/dev/LICENSE) |
| Lucide | Interface icons, including portions derived from Cole Bemis's Feather | [ISC, with MIT for Feather-derived portions](https://github.com/lucide-icons/lucide/blob/main/LICENSE) |
| FastAPI and Pydantic | Local API and data validation | [FastAPI MIT](https://github.com/fastapi/fastapi/blob/master/LICENSE) · [Pydantic MIT](https://github.com/pydantic/pydantic/blob/main/LICENSE) |
| Uvicorn | Local ASGI server | [BSD-3-Clause](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md) |
| NVIDIA Sionna RT | Path solver, CIR, coverage and ITU concrete material model | [Apache-2.0](https://github.com/NVlabs/sionna-rt/blob/main/LICENSE) |
| Mitsuba 3 | Ray-intersection and scene backend | [BSD 3-Clause terms with an upstream enhancements addendum](https://github.com/mitsuba-renderer/mitsuba3/blob/master/LICENSE) |
| Dr.Jit | CUDA computation used by the RT engine | [BSD-3-Clause](https://github.com/mitsuba-renderer/drjit/blob/master/LICENSE) |
| NumPy and SciPy | NumPy FFT and noise generation for OFDM, plus numerical dependencies for RT | [NumPy notice](https://github.com/numpy/numpy/blob/main/LICENSE.txt) · [SciPy notice](https://github.com/scipy/scipy/blob/main/LICENSE.txt) |
| Vite and Vite React plugin | Frontend development and build | [Vite MIT](https://github.com/vitejs/vite/blob/main/LICENSE) · [Plugin MIT](https://github.com/vitejs/vite-plugin-react/blob/main/LICENSE) |
| TypeScript and Playwright | Type checking and browser verification | [TypeScript Apache-2.0](https://github.com/microsoft/TypeScript/blob/main/LICENSE.txt) · [Playwright Apache-2.0](https://github.com/microsoft/playwright/blob/main/LICENSE) |

RadioTwin-6G defines its urban geometry in this repository. The numerical verification script additionally loads Sionna RT's packaged `simple_street_canyon` example and records the resulting modeled paths. The workstation's demo uses the project geometry.
