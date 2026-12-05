# Adapted AGIJobManager commissioning experiment

This experiment uses the independently pinned frozen workload and continues the isolated V5 mock-token prefix. Test review and operator roles are simulated under common administration. Native dual-PQ transactions, state transitions, execution receipts and certificates are actual valueless fixture records. This scope carries no independent production assurance.

## Certified application deployment

At h15, the adapted Manager deployed at `0xea15863af7c0166049ce1cd91d436a291c8efffb` on chain `4643703110461398626`. The receipt recorded 5,513,444 native message gas and 5,541,253 valueless TEST atomic units. The unchanged comparison remains frozen at [45009e6d](https://github.com/MontrealAI/CRYPTOGENESIS/tree/45009e6d1cec715566282e60a97d2e3426212fa9/qualification/agijobmanager_head_to_head), including the native constructor refusal and Geth Bogotá code-deposit failure.

The compiler input differs from the original input only at the reviewed constructor insertion. The released compiler, settings, ABI, deployed runtime template, link references and immutable offsets agree. The Manager's creation template grew 48 bytes. The experiment deployed the eight original libraries and checked the actual Manager runtime byte for byte after applying those exact link and token relocations. On-chain readback confirmed the approved governor and mock token. See [deployment evidence](deployment.json), [receipt sequence](deployment-steps.json) and [build archive](adapted-build-public.tar.gz).

A write-once journal error stopped the first deployment worker after h8 was certified. The continuation first replayed and authenticated h1–8 and compared the existing two CREATE inputs and effects against the allowed sequence. It resumed at h9 using one immutable journal record per height. The retained h1–8 certificates were preserved. The [original error](initial-journal-interruption.log) and [resume time](deployment-resume.time) remain available.

A new virtual environment installed a wheel built from exact native source `598302b4f7b965f8a4efb46e7ffeb2928da7e932`. The installed reader created a [new keyless observer database through h15](installed-restored-h15.json). The [wheel identity](installation.json) records the source and package digest. RC.9 publication and installed-consumer qualification remain separate.

## Reproduction

Check the archives against `SHA256SUMS`. The archive `native-h1-h15.tar.gz` contains only the public genesis, pinned heads, scope, binding and seals. The simulated review bundle contains a public review policy, public key, signed message, detached signature and audit receipt. It contains no signing material for the native fixture. Use the pinned native release-candidate wheel and dependencies. [Native verification driver](../../../../qualification/agijobmanager_head_to_head/NATIVE_LIFECYCLE.md)

**Français.** Le déploiement adapté a été certifié à la hauteur 15. Le compilateur et les paramètres d'origine ont produit le même gabarit de code d'exécution et la même ABI. La revue et l'administration ont été simulées sur le banc d'essai sans valeur. L'échec du contrat inchangé et l'interruption du journal restent conservés.
