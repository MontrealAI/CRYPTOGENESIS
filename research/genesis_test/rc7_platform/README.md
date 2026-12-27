# RC7 · Installed guarded TEST wheel / Paquet TEST installé

[Source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/537fbcaf342c8ebf1c0f6b5d0cfc729007d0c077) · [Two-runner delivery](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52109430176) · [Consumer](../../../.github/workflows/rc7-platform.yml)

This single-use review branch consumes the same inert TEST wheel on Windows x64, Intel Mac and Apple silicon. The runner uses a new virtual environment, loads the wallet entry point from the installed package and checks its files and original RECORD entries. Two separate processes simulate a lost answer and restart against private temporary storage. The application must refuse five actions while the local sink records one delivery. The ledger and gateway are test doubles. This checks portable installation and outbox storage only. See the separate native finality exercises for certified payments. No authority or public service is supplied.

Cette branche de contrôle vérifie le même paquet TEST installé sur Windows x64, Mac Intel et Mac à puce Apple. Deux processus reproduisent la perte d’une réponse puis la reprise locale. Le portefeuille doit refuser cinq opérations et limiter les envois au seul envoi initial. Le registre et la passerelle sont simulés. Ce contrôle ne démontre aucune finalité réelle et ne confère aucune autorisation de lancement.
