# Licence for SOVEREIGN Ω Wallet and its SDK

The MIT License applies to MONTREAL.AI's original contributions in the following source files and directories. This scope includes the wallet, its SDK, the shared runtime required to build and run it, the installer, the wallet guides, and the integration sources.

- `cryptogenesis/{__init__,archive,backup,codec,crypto,custody,detached_signer,financial_gate,governance,history,history_renewal,ledger,ledger_adapter,multihost,network,node,peer_tls,research_storage,sdk,sovereign_pq,sovereign_pq_process,state_pages,submission,wallet,wallet_app,wallet_local,wallet_network,wallet_sdk,wallet_update}.py`
- `cryptogenesis/wallet_web/{index.html,wallet.css,wallet.js}`
- `qualification/{chained_peer,checkpoint_sync,detached_bridge,distributed_peer,native_history,native_signer,peer_tls_fixture,prepared_pq,restored_pq,round_transcript,unified_network,unified_rules,wallet_journey,wallet_package}.py`
- `cryptogenesis/{_evp,_winfile,wallet_storage}.py`, `deploy/{wallet-windows-install,wallet-windows-launcher}.py`, `qualification/windows_wallet_controls.py`
- `deploy/{install-wallet,wallet-macos-launcher}.sh`, `wallet-adapters/`, `tests/{test_wallet_final,test_wallet_portability}.py`, `docs/{WALLET-EN,WALLET-FR,SOVEREIGN-WALLET-SDK}.md`

The original upstream licences apply separately to Project Nayuki's `cryptogenesis/_wallet_qrcode.py` and jsQR's `cryptogenesis/wallet_web/scan-qr.js`. Their notices are retained in that Python source file and in `cryptogenesis/wallet_web/jsqr-LICENSE.txt`.

The Windows distribution retains the Python embedded runtime's upstream notices and the bundled libsodium licence. The desktop installer also retains the licence for its pinned OpenSSL DLLs from CPython's binary dependencies. The runtime lock identifies the exact upstream artifacts.

## MIT License

Copyright (c) 2026 MONTREAL.AI

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
