"use strict";

const fr = {
  omegaLotBudget:"Dépense prévue / plafond du lot", omegaPayment:"Actif de paiement", omegaNative:"Monnaie native", omegaLot:"Lot fongible",
  omegaPayContract:"Identifiant de la collection de paiement", omegaPayLot:"Identifiant du lot de paiement",
  agentDrafts:"Consulter les brouillons du compagnon",agentDraftEmpty:"Aucun brouillon actif pour ce compte.",
  agentMissionID:"Identifiant de mission",agentRevokeReview:"Examiner la révocation de la mission",
  agentRevokeSign:"Révoquer l’autorisation locale de la mission",agentRevoked:"Autorisation locale de la mission révoquée.",
  deviceApprove:"Vérifier et signer sur Ledger",deviceSuite:"Clé de l’appareil",
  proposalInbox:"Propositions du compagnon",refreshHandoffs:"Vérifier les propositions",
  reviewQueued:"Examiner",dismissQueued:"Retirer",milestoneCount:"Nombre de jalons",
  noHandoffs:"Aucune proposition pour ce compte à la hauteur vérifiée.",
  omegaTitle:"Actifs Ω",omegaGuide:"Vérifiez l’actif et ses droits d’utilisation avant de signer. La description est traitée comme une donnée.",
  omega_inspect:"Vérifier et consulter",omega_register:"Enregistrer un actif", "omega_offer-transfer":"Proposer le transfert",
  omega_acquire:"Accepter le transfert", "omega_offer-licence":"Proposer une licence", "omega_accept-licence":"Accepter la licence vérifiée",
  "omega_revoke-licence":"Révoquer une licence",omega_operate:"Autoriser l’utilisation",omega_retire:"Retirer l’actif",
  "omega_quote-licence":"Proposer une licence payante", "omega_buy-licence":"Acheter la licence vérifiée",
  "omega_cancel-quote":"Annuler une offre payante",omegaPrice:"Prix de la licence (unités minimales de l’actif de paiement)",
  omegaDeadline:"Dernier bloc pour acheter",omegaReadPaid:"Vérifiez d’abord l’offre payante de cet actif avec ce compte.",
  "omega_invalidate-qualification":"Invalider la qualification",omegaReason:"Engagement de la justification",omegaInvalidated:"Qualification invalidée",
  omegaContract:"Identifiant du contrat",omegaDescription:"Description de l’actif (.json)",omegaExpiry:"Expire avant le bloc",
  omegaRightOperate:"Utiliser",omegaRightModify:"Modifier",omegaRightReproduce:"Reproduire",omegaRightDistribute:"Distribuer",
  omegaExclusive:"Utilisation exclusive",omegaRevocable:"Révocable",omegaCapability:"Code de capacité",omegaProof:"Télécharger la preuve portable",
  walletGrantTitle:"Autorisations des agents",grantId:"Identifiant de l’autorisation",
  walletGrantGuide:"Relisez l’autorisation vérifiée avant de la révoquer. La révocation prend effet après certification.",
  reviewGrantRevoke:"Examiner la révocation",compute_grant:"Autoriser un agent",compute_revoke:"Révoquer l’autorisation",
  compute_agent_invoke:"Exécuter par délégation",grantAgent:"Agent autorisé",grantContract:"Contrat autorisé",
  grantLimit:"Budget total",grantPerUse:"Plafond par opération",grantRemaining:"Budget restant",grantExpires:"Autorisation valide jusqu’au bloc",

  assetTitle:"Actifs numériques",assetGuide:"Créez une collection, consultez un solde ou relisez une transaction d’une collection vérifiée.",
  asset_inspect:"Consulter le solde",asset_deploy:"Déployer une collection",asset_define:"Définir un actif",
  asset_mint:"Émettre des unités",asset_transfer:"Transférer des unités",asset_revoke:"Révoquer un justificatif",
  assetContract:"Identifiant du contrat de collection",assetIdentity:"Identifiant de l’actif",
  assetRecipient:"Destinataire ou titulaire",assetKind:"Type d’actif",assetQuantity:"Quantité ou plafond d’émission",
  asset_lot:"Unités fongibles",asset_unique:"Objet de collection unique",asset_credential:"Justificatif non transférable",
  assetSubmit:"Continuer",assetCap:"Plafond d’émission",assetLive:"Unités en circulation",assetIssued:"Unités émises",

  compute:"Applications Compute",computeProposal:"Examiner une proposition Compute",
  computeGuide:"Le portefeuille vérifie le réseau choisi et simule la proposition. Relisez l’opération, les frais et les destinataires avant d’autoriser.",
  computeFile:"Proposition Compute (.json)",reviewCompute:"Examiner la proposition",
  computeExplorer:"Explorer l’état certifié des applications",computeSection:"Type de fiche",
  computeContracts:"Contrats",computeJobs:"Mandats et fonds sous séquestre",computeGrants:"Autorisations des agents",
  computeReceipts:"Reçus d’exécution récents",computeKey:"Identifiant de la fiche",
  viewCompute:"Vérifier la fiche",computeDetails:"Paramètres de la transaction simulée",
  evmPreviewTime:"Premier horodatage possible de l’aperçu EVM (UTC)",
  skip:"Accéder au portefeuille",wallet:"Portefeuille",overview:"Vue d’ensemble",send:"Envoyer",receive:"Recevoir",
  activity:"Vérifier",vault:"Coffre et récupération",navVault:"Coffre",local:"Autogarde locale",connecting:"Lecture de l’historique vérifié",
  balance:"Solde vérifié",units:"unités natives",selectAccount:"Choisir un compte",
  account:"Compte",accountGuide:"Choisissez le compte à consulter. Les clés de signature restent dans votre coffre.",
  accountId:"Identifiant du compte",switch:"Afficher le compte",network:"Réseau vérifié",height:"Hauteur de bloc",
  checkpoint:"Point de contrôle attesté",recovery:"Politique de récupération",fees:"Frais du réseau",transfer:"Transfert",
  registration:"Inscription parrainée",feeGuide:"Les montants sont en unités entières. Vérifiez les frais exacts avant de signer.",
  transferDetails:"Détails du transfert",recipient:"Identifiant du destinataire",amount:"Montant en unités natives de base",
  reviewTransfer:"Vérifier le transfert",sponsor:"Parrainer un compte",cardFile:"Fiche de réception (.json)",
  initialAmount:"Montant initial en unités de base",reviewSponsor:"Vérifier le parrainage",receiveCard:"Fiche de réception",
  receiveGuide:"Partagez un compte vérifié pour recevoir un paiement, ou envoyez une nouvelle fiche à un compte existant pour demander un parrainage.",
  keyVault:"Coffre de clés",buildCard:"Préparer une fiche",copy:"Copier l’identifiant",downloadCard:"Télécharger la fiche",
  certification:"Transaction certifiée",verifyGuide:"Retrouvez une transaction signée dans l’historique vérifié localement.",
  transactionId:"Identifiant de transaction",verifyTransaction:"Vérifier la transaction",createVault:"Créer un coffre de clés",
  vaultName:"Nom du coffre",passphrase:"Phrase secrète",confirmPass:"Répéter la phrase secrète",
  restoreBackup:"Restaurer une sauvegarde chiffrée",encryptedBackup:"Sauvegarde chiffrée (.json)",
  exportBackup:"Exporter la sauvegarde chiffrée",downloadBackup:"Télécharger la sauvegarde",credentials:"Identifiants du compte",
  operation:"Opération",set_recovery:"Préparer une politique de récupération",rotate:"Renouveler les clés de dépense",
  recover:"Récupérer l’accès au compte",clear_recovery:"Révoquer la politique de récupération",replacement:"Nouveau coffre de clés",
  reviewOperation:"Vérifier l’opération",importRequest:"Examiner une demande existante",requestFile:"Demande non signée (.json)",
  signingReview:"Vérifier avant de signer",downloadRequest:"Télécharger la demande",signRole:"Rôle de signature",
  authorize:"Autoriser",proof:"Prouver les nouvelles clés",approveSign:"Approuver et signer",fragmentFile:"Importer des fragments signés (.json)",
  downloadFragments:"Télécharger les fragments locaux",assemble:"Assembler la transaction signée",
  downloadEnvelope:"Télécharger la transaction signée",submitSigned:"Soumettre la transaction",
  active:"Actif",pending:"Parrainage requis",configured:"Préparée",unset:"À préparer",chooseVault:"Choisir un coffre",
  sessionRequired:"Ouvrez le lien de session affiché par l’application locale.",
  historyFailed:"L’historique attesté est indisponible.",failure:"Opération refusée. Vérifiez les données et l’état du réseau.",
  verifyBusy:"Le portefeuille est occupé. Réessayez de vérifier la transaction dans un instant.",
  overviewBusy:"Le portefeuille est occupé. Réessayez de consulter votre compte dans un instant.",
  addressBusy:"Le portefeuille est occupé. Réessayez de générer l’adresse dans un instant.",
  accountRequired:"Sélectionnez un compte dans la vue d’ensemble.",copied:"Identifiant copié.",
  equalPass:"Les phrases secrètes doivent correspondre.",vaultCreated:"Coffre créé sur cet appareil.",
  vaultRestored:"Sauvegarde vérifiée et coffre restauré.",cardActive:"Fiche reliée au compte vérifié.",
  cardPending:"Demandez à un compte existant de parrainer cette fiche.",verified:"Inclusion certifiée vérifiée",
  receiptPending:"Aucun reçu vérifié sur cet appareil.",gatewayStatus:"État signalé par le relais",
  fee:"Frais",expiry:"Valide jusqu’au bloc",anchor:"Point de contrôle",approval:"Empreinte de la demande",
  sponsor_account:"Parrainage",signedFragments:"Fragments signés. Assemblez ou échangez les preuves nécessaires.",
  assembled:"Transaction assemblée. Vérifiez son identifiant avant l’envoi.",queued:"Transmission au relais. Vérifiez ensuite l’inclusion.",
  validFile:"Choisissez un fichier JSON de moins de 256 Kio.",offline:"Relais d’envoi absent. Téléchargez la transaction signée.",
  walletReady:"Historique attesté vérifié",total:"Débit total",close:"Fermer"
};
const en = Object.fromEntries([...document.querySelectorAll("[data-t]")].map(el => [el.dataset.t, el.textContent]));
Object.assign(en, {workSponsor:"Sponsor",workEvidence:"Submitted evidence",workVerdict:"Review verdict",
  workChallenge:"Challenge evidence",workPaid:"Payment",workRefund:"Refund",workNoJobs:"This account has no certified Jobs.",
  workReadHeight:"Certified height",workRole:"Your role",workChooseJob:"Select a decision",
  job_submit:"Submit delivery evidence",job_review:"Review submitted work",job_dispute:"Dispute the Job",
  job_accept:"Accept reviewed work",job_settle:"Settle escrow",job_cancel:"Cancel eligible work",
  job_refund:"Refund eligible escrow",workJobProof:"Export certified Job proof",workShowDetails:"Terms and evidence"});
Object.assign(fr, {workTitle:"Mandats et séquestre",workUnavailable:"Connectez et vérifiez un réseau Compute natif pour accéder aux mandats certifiés.",
  workMyJobs:"Mes mandats certifiés",workGuide:"Examinez les obligations, les preuves et le règlement à la hauteur vérifiée par le portefeuille.",
  workRefresh:"Consulter mes mandats",workNext:"Page suivante",workDecision:"Examiner une décision",
  workDecisionEvidence:"Engagement de la preuve",workReview:"Examiner dans le portefeuille",
  workCommissionGuide:"Désignez des participants distincts et engagez les critères d’acceptation avant de financer le séquestre.",
  workJobID:"Identifiant du mandat",workWorker:"Exécutant",workReviewer:"Vérificateur",workArbiter:"Arbitre",
  workDeadline:"Échéance du mandat (hauteur de bloc)",workSpec:"Engagement des critères d’acceptation",
  workFunded:"Montant à financer en unités natives",workReviewFunding:"Examiner le financement",
  workSponsor:"Commanditaire",workEvidence:"Preuve soumise",workVerdict:"Verdict de vérification",
  workChallenge:"Preuve de contestation",workPaid:"Paiement",workRefund:"Remboursement",
  workNoJobs:"Ce compte ne comporte aucun mandat certifié.",workReadHeight:"Hauteur certifiée",workRole:"Votre rôle",
  workChooseJob:"Choisir une décision",workJobProof:"Exporter la preuve du mandat",workShowDetails:"Critères et preuves",
  job_commission:"Commander un mandat",job_submit:"Soumettre la preuve de livraison",job_review:"Examiner le travail soumis",
  job_dispute:"Contester le mandat",job_accept:"Accepter le travail vérifié",job_settle:"Régler le séquestre",
  job_cancel:"Annuler le mandat admissible",job_refund:"Rembourser le séquestre admissible"});
en.computeDetails = "Simulated transaction parameters";
en.wideRecords = "Economic fabric";
fr.wideRecords = "Registre économique";
Object.assign(en, {wideAccountingSource:"Derived from the wallet’s verified checkpoint.",
  wideSupply:"Issued supply",wideLiquid:"Liquid balances",wideEscrow:"Open escrow",
  wideTurnover:"Cumulative transfers and settlements"});
Object.assign(fr, {wideAccountingSource:"Calculé à partir du point de contrôle vérifié par le portefeuille.",
  wideSupply:"Quantité émise",wideLiquid:"Soldes disponibles",wideEscrow:"Montants sous séquestre",
  wideTurnover:"Cumul des transferts et des règlements"});
en.evmPreviewTime = "Earliest EVM preview time (UTC)";
Object.assign(en, {evmAction:"EVM action",evmRuntime:"EVM runtime",evmMethod:"Decoded method (enrolled contract)",
  evmArguments:"Decoded arguments",evmAddress:"Target contract",evmCode:"Certified runtime code commitment",
  evmSelector:"Call selector",evmInput:"Exact input commitment",evmBytes:"Input bytes",evmGas:"Gas limit",
  evmValue:"Native value in base units",evmDebit:"Declared native debit including unsponsored fee reserve (base units)",
  evmEscrowDebit:"Requested escrow withdrawal (base units)",evmFirst:"First atomic leg",
  evmWasmContract:"Wasm contract",evmWasmCode:"Wasm code commitment",evmWasmValue:"Wasm native value (base units)",
  evmSettlement:"Fee settlement rule",evmReviewCaution:"Review limitation",
  evmDecoded:"Decoded arguments do not establish all contract effects or future allowances. Review the exact code and requested permission.",
  evmOpaque:"No enrolled ABI decoder identified these call arguments. Meaning and future allowances are not established. Do not authorize an unexpected or unrecognized request."});
Object.assign(fr, {evmAction:"Action EVM",evmRuntime:"Exécuteur EVM",evmMethod:"Méthode décodée (contrat inscrit)",
  evmArguments:"Arguments décodés",evmAddress:"Contrat cible",evmCode:"Engagement du code certifié",
  evmSelector:"Sélecteur d’appel",evmInput:"Engagement exact des données",evmBytes:"Octets d’entrée",evmGas:"Limite de gaz",
  evmValue:"Valeur native en unités minimales",evmDebit:"Débit natif déclaré, réserve de frais non parrainés comprise (unités minimales)",
  evmEscrowDebit:"Retrait demandé du séquestre (unités minimales)",evmFirst:"Premier volet atomique",
  evmWasmContract:"Contrat Wasm",evmWasmCode:"Engagement du code Wasm",evmWasmValue:"Valeur native Wasm (unités minimales)",
  evmSettlement:"Règle de règlement des frais",evmReviewCaution:"Limites de la vérification",
  evmDecoded:"Le décodage des arguments ne prouve pas tous les effets ni les autorisations futures. Vérifiez le code exact et l’autorisation demandée.",
  evmOpaque:"Aucun décodeur ABI inscrit n’a identifié ces arguments. Leur signification et les autorisations futures ne sont pas établies. N’autorisez pas une demande inattendue ou inconnue."});
en.reviewQueued = "Review";
en.dismissQueued = "Dismiss";
en.milestoneCount = "Milestones";
en.noHandoffs = "No proposals for this account at the verified height.";
Object.assign(en, {compute_grant:"Authorize an agent",compute_revoke:"Revoke agent permission",
  compute_agent_invoke:"Invoke using agent permission",grantAgent:"Authorized agent",grantContract:"Authorized contract",
  grantLimit:"Total budget",grantPerUse:"Per-operation limit",grantRemaining:"Budget remaining",grantExpires:"Permission valid through block"});
Object.assign(en, {omegaLotBudget:"Planned lot spend / ceiling", omegaPayment:"Payment asset", omegaNative:"Native currency", omegaLot:"Fungible lot",
  omegaPayContract:"Payment collection ID", omegaPayLot:"Payment lot ID", omegaOwner:"Record owner",omegaIssuer:"Issuer",omegaId:"Asset identity",omegaDigest:"Description commitment",
  "omega_quote-licence":"Quote a paid licence", "omega_buy-licence":"Buy the verified licence", "omega_cancel-quote":"Cancel a paid quote",
  omegaPrice:"Licence price (smallest payment units)",omegaDeadline:"Last block to buy",omegaReadPaid:"Inspect the current paid quote for this asset and account first.",
  "omega_invalidate-qualification":"Invalidate the qualification",omegaReason:"Reason commitment",omegaInvalidated:"Qualification invalidated",
  omegaRights:"Digital rights",omegaQualified:"Qualification evidence",omegaGranted:"Operating permission",omegaOffer:"Offered licence",
  omegaSettled:"Exact settled Job",omegaUnestablished:"Evidence unestablished",omegaYes:"Yes",omegaNo:"No",omegaPrior:"Current record owner",
  omegaSequence:"Operation sequence",omegaReadOffer:"Inspect the current asset and its offer before accepting the licence."});
Object.assign(fr, {omegaOwner:"Titulaire du registre",omegaIssuer:"Émetteur",omegaId:"Identité de l’actif",omegaDigest:"Engagement de la description",
  omegaRights:"Droits numériques",omegaQualified:"Preuves de qualification",omegaGranted:"Autorisation d’utilisation",omegaOffer:"Licence proposée",
  omegaSettled:"Mandat exact réglé",omegaUnestablished:"Preuve à établir",omegaYes:"Oui",omegaNo:"Non",omegaPrior:"Titulaire actuel",
  omegaSequence:"Séquence de l’opération",omegaReadOffer:"Consultez l’actif et son offre à la hauteur actuelle avant d’accepter."});
Object.assign(en, {usageTitle:"Metered services",usage_inspect:"Verify a service period",usage_fund:"Fund a schedule",
  usage_operate:"Authorize and meter one operation",usage_submit:"Submit certified usage",usage_review:"Review a usage claim",
  usage_accept:"Accept reviewed usage",usage_dispute:"Dispute a usage claim",usage_settle:"Settle and refund the remainder",
  usage_cancel:"Cancel an unused period",usage_refund:"Claim an eligible refund",usageJob:"Certified Job ID",usageFile:"Service schedule (.json)",
  usageEvidence:"Decision or challenge commitment",usageDecision:"Review decision",usageApprove:"Approve",usageReject:"Reject",
  usageCap:"Funded amount in base units",usageRate:"Rate per operation in base units",usageWindows:"Number of service periods",
  usageCount:"Certified operations",usageEnd:"Last service block",usagePay:"Payment in base units",usageRefund:"Refund in base units",
  usageEscrow:"Escrow remaining in base units",usageStatus:"Certified status",usageSponsor:"Sponsor",usageWorker:"Operator",
  usage_open:"Open",usage_submitted:"Submitted",usage_approved:"Approved",usage_rejected:"Rejected",usage_disputed:"Disputed",
  usage_accepted:"Accepted",usage_settled:"Settled",usage_refunded:"Refunded"});
Object.assign(fr, {usageTitle:"Services facturés à l’usage",usage_inspect:"Vérifier une période de service",usage_fund:"Financer un calendrier",
  usage_operate:"Autoriser et comptabiliser une opération",usage_submit:"Soumettre l’usage certifié",usage_review:"Examiner une demande",
  usage_accept:"Accepter l’usage vérifié",usage_dispute:"Contester la demande",usage_settle:"Régler et rembourser le solde",
  usage_cancel:"Annuler une période inutilisée",usage_refund:"Demander un remboursement admissible",usageJob:"Identifiant du mandat certifié",
  usageFile:"Calendrier de service (.json)",usageEvidence:"Engagement de la décision ou de la contestation",usageDecision:"Décision de vérification",
  usageApprove:"Approuver",usageReject:"Rejeter",usageCap:"Montant financé en unités de base",usageRate:"Tarif par opération en unités de base",
  usageWindows:"Nombre de périodes de service",usageCount:"Opérations certifiées",usageEnd:"Dernier bloc de service",
  usagePay:"Paiement en unités de base",usageRefund:"Remboursement en unités de base",usageEscrow:"Solde sous séquestre en unités de base",
  usageStatus:"État certifié",usageSponsor:"Commanditaire",usageWorker:"Opérateur",usage_open:"Ouvert",usage_submitted:"Soumis",
  usage_approved:"Approuvé",usage_rejected:"Rejeté",usage_disputed:"Contesté",usage_accepted:"Accepté",usage_settled:"Réglé",usage_refunded:"Remboursé"});
for (const catalogue of [en,fr]) {
  catalogue.compute_omega_fund_usage=catalogue.usage_fund;
  catalogue.compute_omega_meter_operate=catalogue.usage_operate;
}

en.assetCap = "Issuance cap";
en.assetLive = "Units in circulation";
en.assetIssued = "Units issued";
Object.assign(fr, {
  units:"unités natives",amount:"Montant en unités natives",initialAmount:"Montant initial en unités natives",
  feeGuide:"Les montants suivent la précision vérifiée du réseau. Relisez les frais exacts avant de signer.",
  activity:"Activité",settings:"Réseau",welcome:"Configurez votre portefeuille",
  welcomeGuide:"Connectez un réseau pour ouvrir ou suivre un compte. Vous pouvez créer ou restaurer un coffre chiffré avant de vous connecter.",
  connectNetwork:"Connecter un réseau",openVault:"Ouvrir le coffre",savedAccounts:"Comptes enregistrés",watch:"Suivre en lecture seule",
  watchOnly:"Lecture seule",chooseAccount:"Choisir un compte",recipient:"Identifiant ou adresse du destinataire",
  uploadQR:"Lire le code QR du destinataire",receiveAddress:"Adresse de réception",
  addressGuide:"Partagez l’adresse vérifiée et demandez à l’expéditeur de confirmer le compte et le réseau.",
  showAddress:"Afficher l’adresse et le code QR",receiveQr:"Code QR de réception",copyAddress:"Copier l’adresse de paiement",saveQr:"Enregistrer l’image QR",
  accountHistory:"Activité du compte",historyGuide:"Seules les transactions vérifiées sur cet appareil apparaissent ici.",
  olderActivity:"Afficher les opérations précédentes",outbox:"Transactions signées en attente",
  outboxGuide:"Si la connexion est interrompue, renvoyez exactement la transaction conservée.",
  openAccount:"Ouvrir un compte",openAccountGuide:"Choisissez un identifiant et une phrase secrète. Partagez ensuite la fiche avec un compte actif qui pourra parrainer l’inscription.",
  createAccount:"Créer le compte et la fiche de réception",networkStatus:"État du réseau",networkType:"Type de réseau",
  gatewayOrigin:"Adresse HTTPS du relais",syncHeight:"Dernière hauteur vérifiée",profilePin:"Empreinte du profil",
  sync:"Synchroniser l’historique vérifié",chooseGateway:"Utiliser ce relais",
  profileGuide:"Importez un profil réseau et comparez son empreinte avec une source de confiance distincte.",
  networkFile:"Profil réseau (.json)",trustProfile:"Vérifier et enregistrer le profil",researchScope:"Réseau de recherche sans valeur",
  financialScope:"Profil financier",disconnected:"Aucun réseau connecté",syncRequired:"Synchronisation requise",
  syncing:"Vérification des preuves du réseau…",syncMore:"Preuves vérifiées. Une autre synchronisation est nécessaire.",
  synced:"Les preuves jusqu’à la hauteur indiquée ont été vérifiées.",profileSaved:"Profil enregistré. Synchronisez l’historique pour continuer.",
  gatewaySaved:"Relais sélectionné. Synchronisez l’historique pour le vérifier.",watchSaved:"Compte enregistré en lecture seule.",
  received:"Reçu",sent:"Envoyé",noActivity:"Aucune opération vérifiée pour ce compte dans l’historique conservé.",
  retainedFrom:"Historique vérifié à partir du bloc",completeHistory:"Historique vérifié depuis le premier bloc",
  syncArchive:"Vérifier les blocs précédents",archiveChecked:"Historique vérifié mis à jour.",retry:"Renvoyer",forget:"Retirer du suivi",
  confirmForget:"Retirer cette copie locale ? Une transaction déjà envoyée peut toujours être certifiée.",
  unknownDelivery:"Réponse du relais inconnue. La transaction exacte est conservée pour un nouvel envoi.",
  copiedAddress:"Adresse copiée.",badQr:"Choisissez une image lisible d’un code QR d’adresse SOVEREIGN.",
  importTransfer:"Importer une proposition de transfert",handoffFile:"Proposition de transfert (.json)",
  handoffGuide:"Comparez le destinataire, le montant et les frais avec les renseignements reçus d’une source de confiance.",
  reviewHandoff:"Relire le transfert importé",
  newKeys:"Empreinte des nouvelles clés",chainCommitment:"Réseau signé",verifyId:"Vérifier",savedAccount:"Fiche créée. Téléchargez-la pour demander un parrainage."
});
Object.assign(en, {
  agentDrafts:"Check companion drafts",agentDraftEmpty:"No active draft for this account.",
  agentMissionID:"Mission ID",agentRevokeReview:"Review mission revocation",
  agentRevokeSign:"Revoke local mission authority",agentRevoked:"Local mission authority revoked.",
  deviceApprove:"Review and sign on Ledger",deviceSuite:"Device key",
  active:"Active",pending:"Sponsorship required",configured:"Prepared",unset:"Prepare a policy",chooseVault:"Choose a vault",
  sessionRequired:"Open the session link printed by the local wallet application.",
  historyFailed:"Witnessed history is unavailable.",failure:"The wallet refused this operation. Check the inputs and network state.",
  verifyBusy:"The wallet is busy. Try verifying the transaction again in a moment.",
  overviewBusy:"The wallet is busy. Try viewing your account again in a moment.",
  addressBusy:"The wallet is busy. Try generating the address again in a moment.",
  accountRequired:"Choose an account in Overview first.",copied:"Account ID copied.",equalPass:"Passphrases must match.",
  vaultCreated:"Vault created on this device.",vaultRestored:"Backup verified and vault restored.",cardActive:"Card bound to the verified account.",
  cardPending:"Share this card with an existing account to request sponsorship.",verified:"Certified inclusion verified",
  receiptPending:"No receipt verified on this device.",gatewayStatus:"Gateway report",
  fee:"Fee",expiry:"Valid through block",anchor:"Witness checkpoint",approval:"Request fingerprint",
  sponsor_account:"Sponsorship",signedFragments:"Fragments signed. Assemble or exchange the required proofs.",
  assembled:"Transaction assembled. Review its ID before submission.",queued:"Sent to the gateway. Verify inclusion separately.",
  validFile:"Choose a JSON file smaller than 256 KiB.",offline:"Gateway unavailable. Download the signed transaction.",
  walletReady:"Witnessed history verified",total:"Total debit",close:"Close",receiveQr:"Receiving QR code",
  watchOnly:"Watch only",chooseAccount:"Choose a saved account",researchScope:"Valueless research network",
  financialScope:"Financial network profile",disconnected:"No network connected",syncRequired:"Sync required",
  syncing:"Verifying network proofs…",syncMore:"Proofs verified. Continue syncing to reach the advertised head.",
  synced:"Proofs through the displayed height have been verified.",profileSaved:"Profile saved. Sync its history to continue.",
  gatewaySaved:"Gateway selected. Sync its history to verify it.",watchSaved:"Account saved for watch-only access.",
  received:"Received",sent:"Sent",noActivity:"No certified activity for this account in retained history.",
  retainedFrom:"History verified from block",completeHistory:"History verified from the first block",
  archiveChecked:"Verified history updated.",retry:"Retry",forget:"Remove from outbox",
  confirmForget:"Remove this local copy? A transaction already sent can still be certified.",
  unknownDelivery:"Gateway response unknown. The exact signed transaction is retained for retry.",
  copiedAddress:"Address copied.",badQr:"Choose a readable image of a SOVEREIGN address QR.",
  newKeys:"New key fingerprint",chainCommitment:"Signed network",verifyId:"Verify",
  savedAccount:"Receive card created. Download it to request sponsorship."
});

Object.assign(en, {agentMandate:"Agent mandate",agentMandateFile:"Prepared mandate (.json)",
  agentMandateReview:"Review mandate",agentMandateExact:"Exact approved steps and limits",agentMandateSign:"Authorize reviewed mandate",
  agentMandateBudget:"Maximum funds and fees",agentMandateExpiry:"Expires at certified height",
  agentMandateSaved:"Signed mandate exported",agentMandateRegistered:"Signed mandate enrolled",agentMandateStale:"Review this mandate at the current certified head."});
Object.assign(fr, {agentMandate:"Mandat d’agent",agentMandateFile:"Mandat préparé (.json)",
  agentMandateReview:"Relire le mandat",agentMandateExact:"Étapes et plafonds exacts",agentMandateSign:"Autoriser le mandat relu",
  agentMandateBudget:"Plafonds des fonds et des frais",agentMandateExpiry:"Expire à la hauteur certifiée",
  agentMandateSaved:"Mandat signé exporté",agentMandateRegistered:"Mandat signé inscrit",agentMandateStale:"Relisez le mandat à la hauteur certifiée actuelle."});

const get = id => document.getElementById(id);
Object.assign(en, {
  welcome:"Open your wallet",welcomeGuide:"Create a wallet on this device or recover one from an encrypted backup.",
  createWallet:"Create wallet",recoverWallet:"Recover wallet",allVaultTools:"All vault tools",
  createWalletGuide:"Choose a passphrase of at least 16 characters. It protects the keys on this device.",
  updates:"Wallet updates",checkUpdate:"Check for updates",openUpdate:"Download and open verified installer",
  updateMirror:"Use a release mirror",updateMirrorAddress:"HTTPS mirror directory",
  updateNone:"No newer signed update is available.",updateChecking:"Checking the signed release…",
  updateQualified:"Verified update",updateOpened:"The verified installer is ready. Follow your operating system’s prompts.",
  desktopVersion:"Desktop release",desktopCandidate:"Qualification build"
});
Object.assign(fr, {
  welcome:"Ouvrir votre portefeuille",welcomeGuide:"Créez un portefeuille sur cet appareil ou restaurez une sauvegarde chiffrée.",
  createWallet:"Créer un portefeuille",recoverWallet:"Récupérer un portefeuille",allVaultTools:"Tous les outils du coffre",
  createWalletGuide:"Choisissez une phrase secrète d’au moins 16 caractères. Elle protège les clés sur cet appareil.",
  updates:"Mises à jour du portefeuille",checkUpdate:"Rechercher des mises à jour",openUpdate:"Télécharger et ouvrir le programme vérifié",
  updateMirror:"Utiliser un miroir de publication",updateMirrorAddress:"Répertoire HTTPS du miroir",
  updateNone:"Aucune mise à jour signée plus récente n’est disponible.",updateChecking:"Vérification de la version signée…",
  updateQualified:"Mise à jour vérifiée",updateOpened:"Le programme vérifié est prêt. Suivez les indications de votre système.",
  desktopVersion:"Version pour ordinateur",desktopCandidate:"Version de qualification"
});
const locale = localStorage.getItem("sovereign-language") || navigator.language;
let language = locale?.toLowerCase().startsWith("fr") ? "fr" : "en";
let verifiedUpdate = null;
let updateCheck = 0;
let selected = localStorage.getItem("sovereign-account") || "";
let latest = null;
let verifiedOmega = null;
let verifiedUsage = null;
let inspectedEconomy = null;
let workPage = null, workSelection = null;
let agentReview = null;
let card = null;
let draft = null;
let signed = null;
let newCard = null;
let displayedAddress = null;
let displayedAddressChain = null, displayedAddressAccount = null, legacyReceiveAddress = null;
let receiveGeneration = 0;
let activityCursor = null;
let activityRequest = 0;
let verificationRequest = 0;
let renderedActivity = null;
let syncing = false;
let requestQueue = Promise.resolve();
const localFragments = new Map();
const dialog = get("review-dialog");
let token = sessionStorage.getItem("sovereign-session") || "";
const fragment = location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(fragment)) {
  token = fragment;
  sessionStorage.setItem("sovereign-session", token);
  history.replaceState(null, "", location.pathname + "#overview");
}

Object.assign(en, {collectionCatalogue:"Certified catalogue", assetHolder:"Asset holder", assetDelegate:"Authorized delegate",
  asset_increase:"Increase allowance or approve item", asset_decrease:"Reduce allowance", asset_clear:"Revoke delegate",
  "asset_transfer-from":"Transfer under delegation",asset_burn:"Burn or retire",currencySymbol:"Native fee currency"});
Object.assign(fr, {collectionCatalogue:"Catalogue certifié",assetHolder:"Titulaire de l’actif",assetDelegate:"Délégué autorisé",
  asset_increase:"Augmenter l’autorisation ou déléguer l’objet",asset_decrease:"Réduire l’autorisation",asset_clear:"Révoquer le délégué",
  "asset_transfer-from":"Transférer par délégation",asset_burn:"Détruire ou retirer",currencySymbol:"Monnaie native des frais"});
Object.assign(en, {feePayer:"Network fee payer",senderDebit:"Sender debit",sponsoredFee:"Sponsored network fee"});
Object.assign(fr, {feePayer:"Payeur des frais du réseau",senderDebit:"Débit de l’expéditeur",
  optionalFeeSponsor:"Compte qui parraine les frais (facultatif)",signFee:"Autoriser les frais du réseau",
  sponsoredFee:"Frais de réseau parrainés"});
Object.assign(en, {uploadHandoffQr:"Scan a transfer proposal QR image",
  checkOrRestoreBackup:"Check or restore a backup",checkBackup:"Check backup",
  restoreName:"Vault name for restoration",backupHeight:"Certified block",
  checkBackupGuide:"Check your backup before moving devices. Select an active account in Overview to compare with its certified keys.",
  backup_local:"The backup opened and its keys passed a local check. Select a verified account to check what it can recover.",
  backup_unavailable:"The backup opened and its keys passed a local check. Refresh the network to check the selected account.",
  backup_spending:"The backup contains the keys required by the certified spending policy.",
  backup_recovery:"The backup contains the keys required by the enrolled recovery policy.",
  backup_mismatch:"The backup opened, but its keys satisfy neither the spending nor the recovery policy for this account."});
Object.assign(fr, {uploadHandoffQr:"Lire un code QR de proposition de transfert",
  checkOrRestoreBackup:"Vérifier ou restaurer une sauvegarde",checkBackup:"Vérifier la sauvegarde",
  restoreName:"Nom du coffre à restaurer",backupHeight:"Bloc certifié",
  checkBackupGuide:"Vérifiez votre sauvegarde avant de changer d’appareil. Sélectionnez un compte actif dans la vue d’ensemble pour comparer ses clés certifiées.",
  backup_local:"La sauvegarde s’est ouverte et ses clés ont passé le contrôle local. Sélectionnez un compte vérifié pour vérifier ce qu’elle permet de récupérer.",
  backup_unavailable:"La sauvegarde s’est ouverte et ses clés ont passé le contrôle local. Actualisez le réseau pour vérifier le compte sélectionné.",
  backup_spending:"La sauvegarde contient les clés requises par la politique de dépense certifiée.",
  backup_recovery:"La sauvegarde contient les clés requises par la politique de récupération inscrite.",
  backup_mismatch:"La sauvegarde s’est ouverte, mais ses clés ne satisfont à aucune des politiques de dépense ou de récupération de ce compte."});
Object.assign(fr, {evmCompatibilityAddress:"Votre identifiant 0x · SOVEREIGN Ω uniquement",
  evmCompatibilityWarning:"Ce n’est pas une adresse de dépôt Ethereum. Copiez ou lisez l’adresse de paiement SOVEREIGN complète ci-dessous.",
  fullPaymentAddress:"Adresse de paiement complète liée au réseau",copyLegacyAddress:"Copier l’adresse pour les anciens portefeuilles SOVEREIGN"});
fr.balanceProof = "Exporter la preuve de solde";
const translate = key => (language === "fr" ? fr[key] : en[key]) || en[key] || key;
const set = (id, value) => { get(id).textContent = value; };
function notice(content, error = false, target = dialog.open ? "dialog-notice" : "notice") {
  const element = get(target);
  element.textContent = content || "";
  element.hidden = !content;
  element.dataset.error = String(error);
}
function number(value) {
  if (value === null || value === undefined) return "—";
  try {
    return new Intl.NumberFormat(language === "fr" ? "fr-CA" : "en-CA").format(BigInt(value));
  } catch {
    return String(value);
  }
}
function units(value, decimals = latest?.decimals) {
  if (value === null || value === undefined || !decimals) return number(value);
  const digits = String(value).padStart(decimals + 1, "0");
  const fractional = digits.slice(-decimals).replace(/0+$/, "");
  return number(digits.slice(0, -decimals)) + (fractional ? (language === "fr" ? "," : ".") + fractional : "");
}
const enteredAmount = value => language === "fr" ? value.replace(",", ".") : value;
function applyLocale() {
  document.documentElement.lang = language;
  for (const item of document.querySelectorAll("[data-t]")) {
    item.textContent = translate(item.dataset.t);
  }
  get("language").textContent = language === "fr" ? "EN" : "FR";
  get("language").setAttribute("aria-label", language === "fr" ? "English" : "Français");
  for (const item of document.querySelectorAll("[data-aria-t]")) item.setAttribute("aria-label", translate(item.dataset.ariaT));
  updateOverview();
  if (draft) reviewFields();
  if (workPage) renderWorkJobs();
  if (inspectedEconomy) renderEconomicAccounting();
}
function route() {
  const target = location.hash.slice(1);
  const journey = target === "create" || target === "recover" ? target : "";
  const section = journey ? "vault" : [...document.querySelectorAll(".view")].find(view => view.id === target)?.id || "overview";
  for (const view of document.querySelectorAll(".view")) view.hidden = view.id !== section;
  get("vault").dataset.journey = journey;
  get("vault-journey").hidden = !journey;
  if (journey === "create" && !get("vault-name").value) get("vault-name").value = "wallet";
  if (journey === "recover" && !get("restore-name").value) get("restore-name").value = "wallet";
  for (const item of document.querySelectorAll("#navigation a")) {
    if (item.hash === "#" + section) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  notice("");
  if (section === "activity") loadActivity().catch(error => notice(error.message || translate("failure"), true));
}
function rpc(action, fields, current) {
  const operation = requestQueue.then(() => current && !current() ? undefined : request(action, fields, current));
  requestQueue = operation.catch(() => undefined);
  return operation;
}
async function request(action, fields, retryIfCurrent) {
  if (!token) throw new Error(translate("sessionRequired"));
  const response = await fetch("/api/" + action, {method:"POST", cache:"no-store", headers:{
    "Content-Type":"application/json","Authorization":"Bearer " + token
  }, body:typeof fields === "string" ? fields : JSON.stringify(fields)});
  const data = await response.json();
  // The server refuses a busy request before admission. Only these read-only
  // lookups may retry once inside the same queue slot while still current.
  const readOnlyLookup = action === "verify" || action === "address" || action === "overview";
  if (readOnlyLookup && response.status === 503 && data.error === "wallet is processing another operation") {
    if (retryIfCurrent?.()) return request(action, fields);
    if (action === "overview" && retryIfCurrent && !retryIfCurrent()) return undefined;
    throw new Error(translate(action === "overview" ? "overviewBusy" : action === "address" ? "addressBusy" : "verifyBusy"));
  }
  if (!response.ok) throw new Error(language === "fr" ? translate("failure") : data.error);
  return data;
}
function encoded(value) {
  return btoa(String.fromCharCode(...new TextEncoder().encode(value)));
}
function updateOverview() {
  const network = latest?.network;
  const scope = network?.scope === "research" ? "researchScope" : network?.scope === "financial" ? "financialScope" : null;
  set("network-label", translate(!latest ? "connecting" : !network?.configured ? "disconnected" : latest.verified ? "walletReady" : "syncRequired"));
  get("trust-dot").classList.toggle("verified", Boolean(latest?.verified));
  set("network-scope", scope ? translate(scope) : "");
  get("network-scope").hidden = !scope;
  get("network-scope").dataset.kind = network?.scope || "";
  get("welcome").hidden = !(latest?.managed && !latest.vaults.length && !latest.accounts.length);
  get("desktop-updates").hidden = !latest?.desktop_release;
  get("check-update").hidden = get("update-source").hidden = !latest?.desktop_release?.updates;
  if (latest?.desktop_release) {
    const release = latest.desktop_release;
    set("desktop-release", translate(release.updates ? "desktopVersion" : "desktopCandidate") + " " + number(release.sequence));
  }
  get("network-form").hidden = latest?.managed === false;
  get("gateway-form").hidden = !(network?.configured && latest?.managed);
  get("sync-network").hidden = !(network?.configured && latest?.managed);
  get("new-account-form").hidden = !latest?.verified;
  get("compute-actions").hidden = !latest?.compute_enabled;
  const wideRecords = get("wide-economy-records");
  wideRecords.hidden = wideRecords.disabled = !latest?.wide_economy_enabled;
  if (wideRecords.disabled && get("compute-section").value === wideRecords.value) get("compute-section").selectedIndex = 0;
  get("work-nav").hidden = get("work-content").hidden = !latest?.compute_enabled;
  get("work-unavailable").hidden = Boolean(latest?.compute_enabled);
  if (workPage && (workPage.account !== selected || workPage.tip !== latest?.tip || workPage.chain !== latest?.chain_id)) {
    workPage = null;
    renderWorkJobs();
  }
  get("omega-assets").hidden = !latest?.omega_enabled;
  get("omega-usage").hidden = !latest?.omega_usage_enabled;
  get("omega-payment-selector").hidden = !latest?.omega_lot_enabled;
  if (!latest?.omega_lot_enabled) get("omega-payment").value = "native";
  updateLicencePayment();
  if (verifiedUsage && (verifiedUsage.account !== selected || verifiedUsage.tip !== latest?.tip)) clearUsageReceipt();
  for (const option of document.querySelectorAll("[data-omega-commerce]")) {
    option.hidden = option.disabled = !latest?.omega_commerce_enabled;
    if (option.disabled && option.selected) {
      get("omega-action").value = "inspect";
      get("omega-action").dispatchEvent(new Event("change"));
    }
  }
  if (verifiedOmega && (verifiedOmega.account !== selected || verifiedOmega.asset.height !== latest?.height)) {
    verifiedOmega = null;
    get("omega-facts").hidden = get("omega-download").hidden = true;
  }
  get("proposal-inbox").hidden = !latest?.proposal_inbox;
  get("handoff-list").replaceChildren();
  if (agentReview && (agentReview.account !== selected || agentReview.tip !== latest?.tip)) clearAgentMandate();
  set("status-scope", scope ? translate(scope) : "—");
  set("status-origin", network?.origin || "—");
  set("status-height", number(latest?.height));
  set("status-pin", network?.pin || "—");
  get("transfer-sponsorship").hidden = !latest?.transfer_sponsorship;
  get("fee-sponsor").disabled = !latest?.transfer_sponsorship;
  const account = latest?.account;
  set("balance", units(account?.balance));
  set("native-symbol", latest?.native_symbol || "");
  get("balance").classList.toggle("long-value", Boolean(account?.balance && account.balance.length >= 13));
  get("balance-proof").hidden = !(latest?.verified && latest.balance_proofs && account?.active);
  set("active-account", account?.id || "—");
  set("account-status", translate(account ? account.active ? "active" : "pending" : "selectAccount"));
  set("height", number(latest?.height));
  set("checkpoint", latest?.tip?.slice(0, 19) || "—");
  get("checkpoint").title = latest?.tip || "";
  set("recovery-status", account?.active ? translate(account.recovery ? "configured" : "unset") : "—");
  set("fee-transfer", units(latest?.fees?.transfer));
  set("fee-registration", units(latest?.fees?.registration));
  get("submit-envelope").disabled = !latest?.gateway;
  const tracked = get("tracked-accounts");
  tracked.replaceChildren(new Option(translate("chooseAccount"), ""));
  for (const entry of latest?.accounts || []) {
    const label = entry.watch_only ? entry.name + " · " + translate("watchOnly") : entry.name;
    tracked.add(new Option(label, entry.name));
  }
  if ([...tracked.options].some(entry => entry.value === selected)) tracked.value = selected;
  for (const select of document.querySelectorAll(".vault-choice")) {
    const held = select.value;
    select.replaceChildren(new Option(translate("chooseVault"), ""));
    for (const name of latest?.vaults || []) select.add(new Option(name, name));
    if ([...select.options].some(option => option.value === held)) select.value = held;
  }
  renderOutbox();
}
async function refresh() {
  const account = selected;
  const overview = await rpc("overview", {account}, () => account === selected);
  if (!overview || account !== selected) return;
  if (latest?.chain_id !== overview.chain_id) clearVerification();
  latest = overview;
  if (!overview.verified || (displayedAddressChain && displayedAddressChain !== overview.chain_id)) clearReceiveAddress();
  get("agent-draft-panel").hidden = !overview.agent_drafts;
  get("agent-draft-list").replaceChildren();
  get("receive-account").value ||= selected;
  get("address-account").value ||= selected;
  if (latest?.network?.origin && !get("gateway-origin").value) get("gateway-origin").value = latest.network.origin;
  updateOverview();
}
function needAccount() {
  if (!latest?.account?.active || latest.account.id !== selected) throw new Error(translate("accountRequired"));
  return selected;
}
function download(name, data) {
  const blob = new Blob([typeof data === "string" ? data : JSON.stringify(data), "\n"], {type:"application/json"});
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = name;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
async function readFile(file, limit = 256 * 1024) {
  if (!file || file.size < 1 || file.size > limit) throw new Error(translate("validFile"));
  return file.text();
}
function register(id, action) {
  get(id).addEventListener("submit", async event => {
    event.preventDefault();
    const input = new FormData(event.currentTarget);
    const button = event.submitter;
    const form = event.currentTarget;
    if (button) button.disabled = true;
    try {
      notice("");
      await action(input, form);
    } catch (error) {
      notice(error.message || translate("failure"), true);
    } finally {
      for (const password of form.querySelectorAll('input[type="password"]')) password.value = "";
      if (button) button.disabled = false;
    }
  });
}
function action(id, effect) {
  const button = get(id);
  button.addEventListener("click", async () => {
    button.disabled = true;
    try { await effect(); }
    catch (error) { notice(error.message || translate("failure"), true); }
    finally { button.disabled = false; }
  });
}
function reviewFields() {
  const r = draft.review;
  const previewTime = r.evm_preview_time
    ? new Date(r.evm_preview_time.timestamp * 1000).toISOString()
    : null;
  const rows = [["operation",translate(r.omega_action ? "omega_" + r.omega_action : r.asset_action || r.application_action || r.operation)],
    ["account",r.actor],["recipient",r.recipient],
    ["omegaId",r.omega_identity],["omegaDigest",r.omega_commitment],["omegaPrior",r.omega_from],
    ["omegaRights",r.omega_rights ? nativeRights(r.omega_rights) : null], ["omegaExpiry",r.omega_expiry],
    ["omegaPayment", r.omega_payment_asset ? translate(r.omega_payment_asset === "lot" ? "omegaLot" : "omegaNative") : null],
    ["omegaPayContract",r.payment_contract], ["omegaPayLot",r.payment_lot],
    ["omegaPrice",r.omega_price], ["omegaDeadline",r.omega_deadline],
    ["omegaReason",r.omega_reason],
    ["workJobID",r.work_job],["workSponsor",r.work_sponsor],["workWorker",r.work_worker],
    ["workReviewer",r.work_reviewer],["workArbiter",r.work_arbiter],["workSpec",r.work_spec],
    ["workDeadline",r.work_deadline],["workPaid",r.work_paid === undefined ? null : units(r.work_paid)],
    ["workRefund",r.work_refund === undefined ? null : units(r.work_refund)],
    ["usageDecision",typeof r.work_approve === "boolean" ? translate(r.work_approve ? "usageApprove" : "usageReject") : null],
    ["usageJob",r.usage_job],["usageCap",r.usage_cap],["usageRate",r.usage_rate],["usageWindows",r.usage_windows],
    ["usageCount",r.usage_count],["usageEnd",r.usage_end],["usagePay",r.usage_pay],["usageRefund",r.usage_refund],
    ["omegaExclusive",typeof r.omega_exclusive === "boolean" ? yesNo(r.omega_exclusive) : null],
    ["omegaRevocable",typeof r.omega_revocable === "boolean" ? yesNo(r.omega_revocable) : null],
    ["omegaCapability",r.omega_capability],["omegaSequence",r.omega_sequence],
    ["assetContract",r.asset_contract],["assetIdentity",r.asset_identity],["assetRecipient",r.asset_recipient],
    ["assetHolder",r.asset_holder],["assetDelegate",r.asset_delegate],["collectionCatalogue",r.collection_catalogue],
    ["currencySymbol",latest?.native_symbol],["assetQuantity",r.asset_quantity],["assetKind",r.asset_kind ? translate("asset_" + r.asset_kind) : null],
    ["amount",r.amount === null ? null : units(r.amount)],["fee",units(r.fee)],
    ["feePayer",r.fee_sponsor], [r.fee_sponsor ? "senderDebit" : "total",r.total === null ? null : units(r.total)],
    ["expiry",number(r.expires)],["milestoneCount",r.milestones],["grantId",r.grant],["grantAgent",r.grantee],
    ["grantContract",r.grant_contract],["grantLimit",r.grant_limit === undefined ? null : units(r.grant_limit)],
    ["grantPerUse",r.grant_per_use === undefined ? null : units(r.grant_per_use)],
    ["grantRemaining",r.grant_remaining === undefined ? null : units(r.grant_remaining)],
    ["grantExpires",r.grant_expires === undefined ? null : number(r.grant_expires)],
    ["evmReviewCaution",r.evm_action ? translate(r.evm_method ? "evmDecoded" : "evmOpaque") : null],
    ["evmAction",r.evm_action],["evmRuntime",r.evm_runtime],
    ["evmAddress",r.evm_address ? "0x" + r.evm_address : null],["evmCode",r.evm_code],
    ["evmMethod",r.evm_method],["evmArguments",r.evm_arguments],["evmSelector",r.evm_selector],
    ["evmInput",r.evm_input],["evmBytes",r.evm_bytes],["evmGas",r.evm_gas],
    ["evmValue",r.evm_value],["evmDebit",r.evm_native_debit],["evmEscrowDebit",r.evm_escrow_debit],
    ["evmFirst",r.evm_first],["evmWasmContract",r.evm_wasm_contract],
    ["evmWasmCode",r.evm_wasm_code],["evmWasmValue",r.evm_wasm_value],["evmSettlement",r.evm_fee_settlement],
    ["computeDetails",r.compute],["evmPreviewTime",previewTime],
    ["newKeys",r.new_keys],["chainCommitment",r.chain_id],
    ["anchor",r.tip],["approval",r.approval]];
  const facts = get("review-facts");
  facts.replaceChildren();
  for (const [name, value] of rows) {
    if (value === null || value === undefined) continue;
    const row = document.createElement("div");
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = translate(name);
    dd.textContent = value;
    if (["computeDetails","evmArguments","evmReviewCaution"].includes(name)) dd.classList.add("compute-record");
    if (["anchor","approval","newKeys","chainCommitment","evmAddress","evmCode","evmSelector","evmInput","evmWasmCode"].includes(name)) dd.classList.add("mono");
    row.append(dt, dd);
    facts.append(row);
  }
}
function openReview(request, review) {
  draft = {request,review};
  signed = null;
  localFragments.clear();
  get("approved-result").hidden = true;
  get("fragment-file").value = "";
  get("export-fragments").disabled = true;
  get("assemble").disabled = true;
  get("sign-role").value = "authorize";
  get("sign-role").querySelector('[value="proof"]').disabled = !review.proof_required;
  get("sign-role").querySelector('[value="sponsor"]').disabled = !review.fee_sponsor;
  get("device-role").value = "authorize";
  get("device-role").querySelector('[value="proof"]').disabled = !review.proof_required;
  get("device-sign-form").hidden = !latest?.device_signing;
  notice("", false, "dialog-notice");
  reviewFields();
  dialog.showModal();
}
async function prepare(operation, input) {
  const actor = needAccount(), chain = latest.chain_id;
  const result = await rpc("prepare", {operation, actor, input});
  if (!latest?.verified || selected !== actor || latest.chain_id !== chain || result.review.chain_id !== chain ||
      result.review.actor !== actor) throw new Error(translate("accountRequired"));
  openReview(result.request, result.review);
}
async function switchAccount(name) {
  clearReceiveAddress();
  if (selected !== name) clearVerification();
  selected = name;
  workPage = null;
  renderWorkJobs();
  localStorage.setItem("sovereign-account", selected);
  get("account-id").value = selected;
  get("receive-account").value = selected;
  get("address-account").value = selected;
  await refresh();
}
function smallButton(label, handler) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "quiet";
  button.textContent = translate(label);
  button.addEventListener("click", async () => {
    button.disabled = true;
    try { await handler(); }
    catch (error) { notice(error.message || translate("failure"), true); }
    finally { button.disabled = false; }
  });
  return button;
}
async function loadActivity(older = false) {
  const list = get("activity-list"), account = selected, chain = latest?.chain_id;
  const request = ++activityRequest;
  const active = account && latest?.account?.active && latest.account.id === account;
  const sameHistory = active && renderedActivity?.account === account && renderedActivity.chain === chain;
  const append = older && sameHistory;
  if (!append) activityCursor = null;
  if (!sameHistory) {
    list.replaceChildren();
    set("activity-scope", translate("historyGuide"));
    renderedActivity = null;
  }
  get("older-activity").hidden = true;
  get("sync-archive").hidden = true;
  if (!active) return;
  const result = await rpc("activity", {account,before:activityCursor});
  if (request !== activityRequest || account !== selected || chain !== latest?.chain_id) return;
  if (!append) list.replaceChildren();
  renderedActivity = {account, chain};
  activityCursor = result.next;
  set("activity-scope", result.retained_from === 1 ? translate("completeHistory") :
    translate("retainedFrom") + " " + number(result.retained_from));
  get("sync-archive").hidden = !latest.managed || result.retained_from === 1;
  if (!result.entries.length && !append) {
    const empty = document.createElement("li");
    empty.className = "activity-empty";
    empty.textContent = translate("noActivity");
    list.append(empty);
  }
  for (const item of result.entries) {
    const row = document.createElement("li");
    const text = document.createElement("div");
    const title = document.createElement("strong");
    const detail = document.createElement("p");
    const isIncoming = item.to === selected && item.from !== selected;
    title.textContent = item.amount === null ? translate(item.operation) :
      translate(isIncoming ? "received" : "sent") + " " + units(item.amount);
    detail.textContent = [isIncoming ? item.from : item.to, translate("height") + " " + number(item.height)].filter(Boolean).join(" · ");
    if (item.fee_sponsor) {
      if (item.fee_sponsor === selected && !isIncoming) {
        title.textContent = translate("sponsoredFee") + " " + units(item.fee);
      }
      detail.textContent += " · " + translate("feePayer") + " " + item.fee_sponsor + " (" + units(item.fee) + ")";
    }
    text.append(title, detail);
    row.append(text, smallButton("verifyId", () => {
      if (account !== selected || chain !== latest?.chain_id) return;
      get("transaction-id").value = item.id;
      return verifyTransaction(item.id, item.block_id);
    }));
    list.append(row);
  }
  get("older-activity").hidden = !activityCursor;
}
function renderOutbox() {
  const list = get("outbox-list");
  list.replaceChildren();
  for (const id of latest?.pending || []) {
    const row = document.createElement("li");
    const identifier = document.createElement("code");
    const buttons = document.createElement("div");
    buttons.className = "actions";
    identifier.textContent = id;
    buttons.append(smallButton("retry", async () => {
      const result = await rpc("retry", {id});
      await refresh();
      notice(translate(deliveryMessage(result.delivery)));
    }), smallButton("forget", async () => {
      if (window.confirm(translate("confirmForget"))) {
        await rpc("forget", {id});
        await refresh();
      }
    }));
    row.append(identifier, buttons);
    list.append(row);
  }
  get("outbox").hidden = !latest?.pending?.length;
}
function deliveryMessage(state) {
  return state === "verified" ? "verified" : state === "unknown" ? "unknownDelivery" : "queued";
}
function drawQr(matrix) {
  const canvas = get("address-qr");
  const pixels = 4;
  canvas.width = canvas.height = (matrix.length + 8) * pixels;
  const context = canvas.getContext("2d");
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = "#110c20";
  matrix.forEach((row, y) => [...row].forEach((cell, x) => {
    if (cell === "1") context.fillRect((x + 4) * pixels, (y + 4) * pixels, pixels, pixels);
  }));
}
async function syncNetwork(showResult = true) {
  if (syncing || !latest?.managed || !latest?.network?.configured || dialog.open) return;
  syncing = true;
  get("sync-network").disabled = true;
  if (showResult) notice(translate("syncing"));
  try {
    const outcome = await rpc("sync", {});
    await refresh();
    if (location.hash === "#activity") await loadActivity();
    if (showResult) notice(translate(outcome.more ? "syncMore" : "synced"));
  } catch (error) {
    await refresh();
    throw error;
  } finally {
    syncing = false;
    get("sync-network").disabled = false;
  }
}
register("account-form", async input => {
  await switchAccount(input.get("account"));
});
get("tracked-accounts").addEventListener("change", () => {
  if (get("tracked-accounts").value) switchAccount(get("tracked-accounts").value).catch(error => notice(error.message, true));
});
action("watch-account", async () => {
  const result = await rpc("track", {account:get("account-id").value.trim()});
  await switchAccount(result.name);
  notice(translate("watchSaved"));
});
register("network-form", async input => {
  clearReceiveAddress();
  const profile = await readFile(get("network-file").files[0], 2 * 1024 * 1024 - 2048);
  // Keep native 63-bit values as the exact JSON supplied by the network profile.
  const pin = JSON.stringify(input.get("pin").trim());
  const origin = JSON.stringify(input.get("origin").trim());
  await rpc("connect", '{"profile":' + profile + ',"pin":' + pin + ',"origin":' + origin + '}');
  await refresh();
  notice(translate("profileSaved"));
  await syncNetwork();
});
register("gateway-form", async input => {
  clearReceiveAddress();
  await rpc("gateway", {origin:input.get("origin").trim()});
  await refresh();
  notice(translate("gatewaySaved"));
});
action("sync-network", () => syncNetwork());
register("send-form", input => {
  const payment = {to:input.get("to"),display_amount:enteredAmount(input.get("amount"))};
  const sponsor = input.get("fee_sponsor")?.trim();
  if (sponsor) payment.fee_sponsor = sponsor;
  return prepare("transfer", payment);
});
get("asset-action").addEventListener("change", () => {
  const action = get("asset-action").value;
  get("asset-identity-fields").hidden = action === "deploy";
  get("asset-target-fields").hidden = !["mint","transfer","revoke"].includes(action);
  get("asset-kind-fields").hidden = action !== "define";
  get("asset-amount-fields").hidden = ["inspect","deploy"].includes(action);
  get("asset-result").hidden = true;
});
register("asset-form", async input => {
  const action = input.get("action");
  const account = needAccount();
  const fields = {account, action, contract:input.get("contract"),
    asset:action === "deploy" ? "" : input.get("asset"),
    other:action === "define" ? input.get("kind") : action === "deploy" ? "" : input.get("other"),
    amount:action === "deploy" ? "" : input.get("amount")};
  const panel = get("asset-result");
  panel.hidden = true;
  if (action !== "inspect") {
    const result = await rpc("prepare-asset", fields);
    openReview(result.request, result.review);
    return;
  }
  const record = await rpc("inspect-asset", {account,contract:fields.contract,asset:fields.asset});
  const values = [["assetKind",translate("asset_" + record.kind)],["balance",number(record.balance)],
    ["assetCap",number(record.cap)],["assetLive",number(record.live)],["assetIssued",number(record.issued)],
    ["height",number(record.height)]];
  panel.replaceChildren();
  for (const [label,value] of values) {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = translate(label);
    detail.textContent = value;
    row.append(term,detail);
    panel.append(row);
  }
  panel.hidden = false;
});
action("refresh-handoffs", async () => {
  const account = needAccount();
  const response = await rpc("proposal-inbox", {account});
  if (account !== needAccount()) return;
  const list = get("handoff-list");
  list.replaceChildren();
  if (!response.proposals.length) {
    const empty = document.createElement("li");
    empty.textContent = translate("noHandoffs");
    list.append(empty);
  }
  for (const entry of response.proposals) {
    const row = document.createElement("li");
    const label = document.createElement("span");
    label.textContent = entry.action;
    row.append(label);
    for (const [name,route] of [["reviewQueued","review-inbox"],["dismissQueued","dismiss-inbox"]]) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "quiet";
      button.textContent = translate(name);
      button.addEventListener("click", async () => {
        button.disabled = true;
        try {
          if (needAccount() !== account) return;
          const result = await rpc(route, {account,id:entry.id});
          if (route === "review-inbox") openReview(result.request,result.review);
          else row.remove();
        } catch (error) {
          notice(error.message || translate("failure"), true);
        } finally {
          button.disabled = false;
        }
      });
      row.append(button);
    }
    list.append(row);
  }
});
action("review-compute", async () => {
  const input = get("compute-handoff");
  const proposal = await readFile(input.files[0], 64 * 1024);
  const result = await rpc("prepare-compute", {account:needAccount(), proposal});
  input.value = "";
  openReview(result.request, result.review);
});
function clearAgentMandate() {
  agentReview = null;
  get("agent-authorize-form").hidden = get("agent-exact").hidden = true;
  get("agent-statement").textContent = "";
  get("agent-summary").textContent = "";
}
get("agent-file").addEventListener("change",clearAgentMandate);
async function inspectMandate(input, account, tip) {
  clearAgentMandate();
  const reviewed = await rpc(input.draft ? "review-agent-draft" : "review-agent",{account,...input});
  if (needAccount() !== account || latest.tip !== tip) return;
  agentReview = {account,tip,reviewed};
  get("agent-summary").textContent = `${reviewed.owner} → ${reviewed.principal} · ${translate("agentMandateBudget")} ${reviewed.budget.maximum_funds} / ${reviewed.budget.maximum_fees} · ${translate("agentMandateExpiry")} ${reviewed.expires}`;
  for (const limit of reviewed.budget.asset_limits || []) {
    const detail = document.createElement("div");
    detail.textContent = `${translate("omegaPayContract")} ${limit.payment_contract} · ${translate("omegaPayLot")} ${limit.payment_lot} · ${translate("omegaLotBudget")} ${limit.planned} / ${limit.maximum}`;
    get("agent-summary").append(detail);
  }
  get("agent-statement").textContent = reviewed.statement;
  get("agent-exact").hidden = get("agent-authorize-form").hidden = false;
}
action("agent-review",async()=>{
  const account = needAccount(), tip = latest.tip;
  const mandate = await readFile(get("agent-file").files[0],64 * 1024);
  await inspectMandate({mandate},account,tip);
});
action("agent-drafts",async()=>{
  const account = needAccount(), tip = latest.tip;
  const {drafts} = await rpc("agent-drafts",{account});
  if (needAccount() !== account || latest.tip !== tip) return;
  const list = get("agent-draft-list");
  list.replaceChildren();
  for (const draft of drafts) {
    const row = document.createElement("li"), button = smallButton("agentMandateReview",
      () => inspectMandate({draft:draft.id},account,tip));
    row.append(document.createTextNode(draft.id.slice(0,12) + " "),button);
    list.append(row);
  }
  if (!drafts.length) list.textContent = translate("agentDraftEmpty");
});
let revocation = null;
register("agent-revoke-review-form",async fields=>{
  const account = needAccount(), tip = latest.tip;
  const approved = await rpc("review-agent-revocation",{account,mission:fields.get("mission").trim()});
  if (needAccount() !== account || latest.tip !== tip) return;
  revocation = {approved,tip};
  get("agent-revoke-exact").textContent = approved.mission;
  get("agent-revoke-form").hidden = false;
});
register("agent-revoke-form",async fields=>{
  if (!revocation || revocation.approved.account !== needAccount() || revocation.tip !== latest.tip) {
    throw Error(translate("agentMandateStale"));
  }
  await rpc("revoke-agent",{...revocation.approved,vault:fields.get("vault"),password:encoded(fields.get("password"))});
  revocation = null;
  get("agent-revoke-form").hidden = true;
  notice(translate("agentRevoked"));
});
register("agent-authorize-form",async fields=>{
  const account = needAccount(), current = agentReview;
  if (!current || current.account !== account || current.tip !== latest.tip) throw Error(translate("agentMandateStale"));
  const result = await rpc("authorize-agent",{account, mandate:current.reviewed.statement, approval:current.reviewed.approval,
    vault:fields.get("vault"),password:encoded(fields.get("password"))});
  clearAgentMandate();
  download("sovereign-agent-mandate.json",result.document);
  get("agent-summary").textContent = result.mission
    ? `${translate("agentMandateRegistered")} · ${result.mission}` : translate("agentMandateSaved");
});
register("revoke-grant-form", async input => {
  const result = await rpc("revoke-compute-grant", {account:needAccount(), grant:input.get("grant").trim()});
  openReview(result.request, result.review);
});
const nativeRights = list => list.map(right => translate("omegaRight" + right[0].toUpperCase() + right.slice(1))).join(", ");
const yesNo = value => translate(value ? "omegaYes" : "omegaNo");
function updateLicencePayment() {
  const sponsorship = latest?.compute_fee_sponsorship && get("omega-action").value !== "inspect";
  get("omega-fee-sponsorship").hidden = !sponsorship;
  get("omega-fee-sponsor").disabled = !sponsorship;
  const lot = latest?.omega_lot_enabled && get("omega-action").value === "quote-licence" && get("omega-payment").value === "lot";
  get("omega-lot-fields").hidden = !lot;
  for (const id of ["omega-pay-contract", "omega-pay-lot"]) {
    get(id).required = Boolean(lot);
    get(id).disabled = !lot;
  }
}
get("omega-payment").addEventListener("change", updateLicencePayment);
get("omega-action").addEventListener("change", () => {
  updateLicencePayment();
  const action = get("omega-action").value;
  const selling = action === "quote-licence", offering = selling || action === "offer-licence";
  get("omega-file-field").hidden = !["inspect", "register"].includes(action);
  get("omega-recipient-field").hidden = !["offer-transfer", "offer-licence", "revoke-licence", "quote-licence", "cancel-quote"].includes(action);
  get("omega-licence-fields").hidden = !offering;
  get("omega-commercial-fields").hidden = !selling;
  get("omega-use-field").hidden = action !== "operate";
  get("omega-until").required = offering;
  get("omega-price").required = get("omega-deadline").required = selling;
  get("omega-capability").required = action === "operate";
});
register("omega-asset-form", async input => {
  const account = needAccount(), action = input.get("action"), contract = input.get("contract").trim();
  let parameters = {};
  if (["inspect", "register"].includes(action)) parameters = {description:await readFile(input.get("description"), 16 * 1024)};
  if (["offer-transfer", "revoke-licence", "cancel-quote"].includes(action)) parameters = {recipient:input.get("recipient").trim() || null};
  if (["offer-licence", "quote-licence"].includes(action)) parameters = {recipient:input.get("recipient").trim(), rights:input.getAll("rights"),
    until:input.get("until").trim(), exclusive:input.has("exclusive"), revocable:input.has("revocable")};
  if (action === "quote-licence") Object.assign(parameters, {price:input.get("price").trim(), deadline:input.get("deadline").trim()});
  if (action === "quote-licence" && latest?.omega_lot_enabled && input.get("payment") === "lot") {
    Object.assign(parameters, {payment_contract:input.get("payment_contract").trim(), payment_lot:input.get("payment_lot").trim()});
  }
  if (action === "operate") parameters = {capability:input.get("capability").trim()};
  if (action === "accept-licence") {
    if (verifiedOmega?.account !== account || verifiedOmega?.contract !== contract || !verifiedOmega?.asset.principal.offer) {
      throw Error(translate("omegaReadOffer"));
    }
    parameters = {exact_terms:verifiedOmega.asset.principal.offer_terms};
  }
  if (action === "buy-licence") {
    if (verifiedOmega?.account !== account || verifiedOmega?.contract !== contract || !verifiedOmega?.asset.principal.paid_quote) {
      throw Error(translate("omegaReadPaid"));
    }
    parameters = {quote:verifiedOmega.asset.principal.paid_quote};
  }
  const intent = {account, action, contract, parameters};
  const sponsor = input.get("fee_sponsor")?.trim();
  if (sponsor) intent.fee_sponsor = sponsor;
  const response = await rpc("omega-asset", intent);
  if (needAccount() !== account) return;
  if (!response.asset) return openReview(response.request, response.review);
  verifiedOmega = {account, contract, ...response};
  paintOmega();
});
function paintOmega() {
  if (!verifiedOmega) return;
  const view = verifiedOmega.asset, facts = get("omega-facts"), offer = view.principal.offer;
  const rows = [["omegaOwner",view.owner],["omegaIssuer",view.issuer],["omegaId",view.id],["height",view.height],
    ["omegaQualified",translate({"exact-settled-job":"omegaSettled",invalidated:"omegaInvalidated"}[view.qualification] || "omegaUnestablished")],
    ["omegaGranted",yesNo(view.principal.can_operate)]];
  if (view.principal.licence_active) rows.push(["omegaRights",nativeRights(view.principal.licence.rights)],
    ["omegaExpiry",view.principal.licence.expires]);
  if (offer) rows.push(["omegaOffer",nativeRights(offer.rights)], ["omegaExpiry",offer.expires],
    ["omegaExclusive",yesNo(offer.exclusive)],["omegaRevocable",yesNo(offer.revocable)]);
  if (view.principal.paid_quote) {
    const quote = view.principal.paid_quote;
    rows.push(["omegaPayment",translate(quote.payment_lot ? "omegaLot" : "omegaNative")]);
    if (quote.payment_lot) rows.push(["omegaPayContract",quote.payment_contract], ["omegaPayLot",quote.payment_lot]);
  }
  if (view.principal.paid_quote) rows.push(["omegaPrior",view.quote_seller], ["omegaPrice",view.principal.paid_quote.amount],
    ["omegaDeadline",view.principal.paid_quote.deadline], ["omegaRights",nativeRights(view.quote_rights.rights)],
    ["omegaExpiry",view.quote_rights.expires], ["omegaExclusive",yesNo(view.quote_rights.exclusive)],
    ["omegaRevocable",yesNo(view.quote_rights.revocable)]);
  facts.replaceChildren();
  for (const [key, value] of rows) {
    const row = document.createElement("div"), label = document.createElement("dt"), detail = document.createElement("dd");
    label.textContent = translate(key);
    detail.textContent = value;
    row.append(label, detail);
    facts.append(row);
  }
  facts.hidden = get("omega-download").hidden = false;
}
action("omega-download", () => {
  if (verifiedOmega) download("omega-asset-proof.json", verifiedOmega.proof);
});
function clearUsageReceipt() {
  verifiedUsage = null;
  get("usage-facts").hidden = get("usage-download").hidden = true;
}
get("usage-action").addEventListener("change", () => {
  const selectedAction = get("usage-action").value;
  for (const [name, visible] of Object.entries({job:selectedAction !== "fund", file:selectedAction === "fund",
    capability:selectedAction === "operate", evidence:["review", "dispute"].includes(selectedAction), decision:selectedAction === "review"})) {
    get(`usage-${name}-field`).hidden = !visible;
    get(`usage-${name}`).required = visible;
  }
  clearUsageReceipt();
});
get("usage-job").addEventListener("input", clearUsageReceipt);
register("usage-form", async input => {
  const account = needAccount(), selectedAction = input.get("action"), job = input.get("job").trim();
  const tip = latest?.tip;
  let parameters = {};
  if (selectedAction === "fund") parameters = {document:await readFile(input.get("document"), 32 * 1024)};
  if (selectedAction === "operate") parameters = {capability:input.get("capability").trim()};
  if (selectedAction === "review") parameters = {approve:input.get("decision") === "approve", verdict:input.get("evidence").trim()};
  if (selectedAction === "dispute") parameters = {challenge:input.get("evidence").trim()};
  const result = await rpc("omega-usage", {account, action:selectedAction, job:selectedAction === "fund" ? "" : job, parameters});
  if (needAccount() !== account || latest?.tip !== tip) return;
  if (!result.proof) return openReview(result.request, result.review);
  verifiedUsage = {account, tip, proof:result.proof};
  const facts = get("usage-facts");
  facts.replaceChildren();
  for (const [key, value] of [["usageJob",result.identity],["usageStatus",translate(`usage_${result.status}`)],
    ["usageSponsor",result.sponsor],["usageWorker",result.worker],["usageCap",result.cap],["usageEscrow",result.escrow],
    ["usagePay",result.paid],["usageRefund",result.refunded]]) {
    const row = document.createElement("div"), label = document.createElement("dt"), detail = document.createElement("dd");
    label.textContent = translate(key); detail.textContent = value;
    row.append(label, detail); facts.append(row);
  }
  facts.hidden = get("usage-download").hidden = false;
});
action("usage-download", () => {
  if (verifiedUsage) download("omega-usage-proof.json", verifiedUsage.proof);
});

function renderWorkJobs() {
  const list = get("work-list");
  list.replaceChildren();
  workSelection = null;
  get("work-action-form").hidden = true;
  get("work-next").hidden = !workPage?.next;
  set("work-status", workPage ? `${translate("workReadHeight")} ${number(workPage.height)} · ${workPage.account}` : "");
  if (!workPage) return;
  if (!workPage.jobs.length) {
    const line = document.createElement("li");
    line.textContent = translate("workNoJobs");
    list.append(line);
  }
  for (const job of workPage.jobs) {
    const current = workPage;
    const row = document.createElement("li"), heading = document.createElement("strong");
    heading.textContent = `${job.id} · ${translate("usage_" + job.phase)}`;
    const role = document.createElement("span");
    const roleLabels = {sponsor:"workSponsor",worker:"workWorker",reviewer:"workReviewer",arbiter:"workArbiter"};
    role.textContent = `${translate("workRole")} · ${job.roles.map(role=>translate(roleLabels[role])).join(", ")}`;
    const details = document.createElement("details"), summary = document.createElement("summary");
    summary.textContent = translate("workShowDetails");
    details.append(summary);
    for (const [key,value] of [["workSponsor",job.sponsor],["workWorker",job.worker],["workReviewer",job.reviewer],
      ["workArbiter",job.arbiter],["workDeadline",number(job.expires)],["usageEscrow",number(job.escrow)],
      ["workPaid",units(job.paid)],["workRefund",units(job.refunded)],["workSpec",job.spec],
      ["workEvidence",job.evidence],["workVerdict",job.verdict],["workChallenge",job.challenge]]) {
      if (value === null) continue;
      const field = document.createElement("p");
      field.textContent = `${translate(key)} · ${value}`;
      details.append(field);
    }
    const controls = document.createElement("div");
    controls.className = "actions";
    if (job.actions.length) controls.append(smallButton("workChooseJob", () => {
      if (workPage !== current) return;
      workSelection = {job,current};
      set("work-action-job",job.id);
      get("work-action").replaceChildren(...job.actions.map(item => new Option(translate("job_" + item),item)));
      updateWorkDecision();
      get("work-action-form").hidden = false;
      get("work-action").focus();
    }));
    controls.append(smallButton("workJobProof", async () => {
      const account = needAccount();
      if (workPage !== current || account !== current.account) return;
      const result = await rpc("job-proof",{account,job:job.id,root:current.root});
      if (workPage === current) download("sovereign-certified-job-proof.json",result.document);
    }));
    row.append(heading,role,details,controls);
    list.append(row);
  }
}
async function loadWorkJobs(cursor = null) {
  const account = needAccount(), tip = latest.tip;
  const page = await rpc("jobs",{account,after:cursor?.next ?? "",root:cursor?.root ?? null});
  if (selected !== account || latest.tip !== tip || page.chain !== latest.chain_id || page.account !== account) return;
  workPage = {...page,tip};
  renderWorkJobs();
}
function updateWorkDecision() {
  const action = get("work-action").value;
  const hasCommitment = action === "review" || action === "dispute" ||
    action === "submit" && workSelection?.job.kind !== "metered";
  set("work-commitment-label",translate(action === "review" ? "workVerdict" : action === "dispute" ? "workChallenge" : "workDecisionEvidence"));
  get("work-commitment-field").hidden = !hasCommitment;
  get("work-commitment").required = hasCommitment;
  get("work-commitment").value = "";
  get("work-approval-field").hidden = action !== "review";
  get("work-approval").value = "false";
}
action("work-refresh",()=>loadWorkJobs());
action("work-next",async()=>{
  if (workPage?.next) await loadWorkJobs(workPage);
});
get("work-action").addEventListener("change",updateWorkDecision);
register("work-action-form",async input=>{
  const saved = workSelection, account = needAccount(), action = input.get("action");
  if (!saved || saved.current !== workPage || workPage.account !== account) throw Error(translate("workNoJobs"));
  const commitment = input.get("commitment").trim();
  const decision = action === "review" ? {verdict:commitment,approve:input.get("approve") === "true"}
    : action === "dispute" ? {challenge:commitment}
    : action === "submit" && saved.job.kind !== "metered" ? {evidence:commitment} : {};
  const result = await rpc("job-action",{account,job:saved.job.id,root:saved.current.root,action,decision});
  if (workSelection === saved) openReview(result.request,result.review);
});
register("work-commission-form",async input=>{
  const account = needAccount();
  const fields = Object.fromEntries(["job","worker","reviewer","arbiter","expires","spec"].map(key=>[key,input.get(key).trim()]));
  const result = await rpc("job-commission",{account,terms:{...fields,display_amount:enteredAmount(input.get("amount").trim())}});
  if (selected === account) openReview(result.request,result.review);
});
function renderEconomicAccounting() {
  get("economic-accounting").hidden = !inspectedEconomy;
  if (!inspectedEconomy) return;
  const {record, accounting} = inspectedEconomy;
  const decimals = accounting.supply.decimals;
  set("economic-asset-name", record.name);
  set("economic-supply", units(accounting.supply.atoms, decimals));
  set("economic-liquid", units(accounting.liquid_atoms, decimals));
  set("economic-escrow", units(accounting.liability_atoms, decimals));
  set("economic-turnover", units(accounting.gross_atoms, decimals));
}
register("compute-record-form", async input => {
  const output = get("compute-record");
  output.hidden = true;
  inspectedEconomy = null;
  renderEconomicAccounting();
  const section = input.get("section");
  const result = await rpc("inspect-compute", {section, key:input.get("key").trim()});
  if (section === "wide_economy") {
    const view = JSON.parse(result.document);
    if (view.accounting) inspectedEconomy = view;
    renderEconomicAccounting();
  }
  output.textContent = result.document;
  output.hidden = false;
});
action("balance-proof", async () => {
  const proof = await rpc("balance-proof", {account:needAccount(),tip:latest.tip});
  download("native-balance-proof.json", proof.document);
});
async function reviewTransferHandoff(proposal, account) {
  const result = await rpc("prepare-handoff", {account, proposal});
  if (selected !== account || result.review.chain_id !== latest?.chain_id) {
    throw new Error(translate("accountRequired"));
  }
  openReview(result.request, result.review);
}
action("review-handoff", async () => {
  const account = needAccount();
  const input = get("transfer-handoff");
  await reviewTransferHandoff(await readFile(input.files[0], 2048), account);
  input.value = "";
});
async function readQR(file, limit) {
  if (!file || file.size > 8 * 1024 * 1024) throw new Error(translate("badQr"));
  const bitmap = await createImageBitmap(file);
  let result;
  try {
    const canvas = document.createElement("canvas");
    const ratio = Math.min(1, 1024 / Math.max(bitmap.width, bitmap.height));
    canvas.width = Math.max(1, Math.round(bitmap.width * ratio));
    canvas.height = Math.max(1, Math.round(bitmap.height * ratio));
    const context = canvas.getContext("2d", {willReadFrequently:true});
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    result = window.jsQR(context.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height);
  } finally {
    bitmap.close();
  }
  if (!result?.data || result.data.length > limit) throw new Error(translate("badQr"));
  return result.data;
}
function qrImport(panel, field, accept) {
  get(panel).hidden = typeof window.jsQR !== "function" || typeof window.createImageBitmap !== "function";
  const input = get(field);
  input.addEventListener("change", async () => {
    const file = input.files[0];
    input.value = "";
    try {
      await accept(file);
    } catch (error) {
      notice(error.message || translate("badQr"), true);
    }
  });
}
qrImport("qr-import", "qr-file", async file => {
  const chain = latest?.chain_id, actor = selected, field = get("recipient"), previous = field.value;
  if (!latest?.verified || !chain) throw new Error(translate("accountRequired"));
  const value = await readQR(file, 384);
  if (!value.startsWith("sovereign:v1:") && !value.startsWith("sovereign:pay-native:v1:")) throw new Error(translate("badQr"));
  const checked = await rpc("payment-recipient", {address:value, chain_id:chain});
  if (!latest?.verified || latest.chain_id !== chain || checked.chain_id !== chain ||
      checked.address !== value || selected !== actor || field.value !== previous) throw new Error(translate("accountRequired"));
  field.value = value;
});
qrImport("handoff-qr-import", "handoff-qr-file", async file => {
  const account = needAccount();
  await reviewTransferHandoff(await readQR(file, 2048), account);
});
register("sponsor-form", async input => prepare("sponsor_account", {
  card:await readFile(get("new-card").files[0]),display_amount:enteredAmount(input.get("amount"))
}));
function clearReceiveAddress() {
  receiveGeneration += 1;
  displayedAddress = displayedAddressChain = displayedAddressAccount = legacyReceiveAddress = null;
  get("address-result").hidden = true;
  get("evm-address-details").hidden = true;
  get("copy-legacy-address").hidden = true;
  set("address-text", "");
  set("evm-address-text", "");
  set("receive-network-scope", "");
}
function requireReceiveAddress() {
  if (!displayedAddress || !latest?.verified || displayedAddressChain !== latest.chain_id ||
      displayedAddressAccount !== get("address-account").value) {
    clearReceiveAddress();
    throw new Error(translate("accountRequired"));
  }
}
get("address-account").addEventListener("input", clearReceiveAddress);
register("address-form", async input => {
  clearReceiveAddress();
  const account = input.get("account"), chain = latest?.chain_id, generation = receiveGeneration;
  const current = () => location.hash === "#receive" && receiveGeneration === generation &&
                        latest?.verified && latest.chain_id === chain && get("address-account").value === account;
  if (!chain || !current()) throw new Error(translate("accountRequired"));
  const result = await rpc("address", {account}, current);
  if (!result || !current() || result.account !== account || result.address !== "sovereign:v1:" + chain + ":" + account) {
    throw new Error(translate("accountRequired"));
  }
  const alias = /^0x[0-9a-fA-F]{40}$/.test(result.evm_address || "") ? result.evm_address : "";
  const enhanced = Boolean(alias && result.payment_qr && result.payment_address ===
                           "sovereign:pay-native:v1:" + chain + ":" + alias + ":" + account);
  legacyReceiveAddress = result.address;
  displayedAddress = enhanced ? result.payment_address : result.address;
  displayedAddressChain = chain;
  displayedAddressAccount = account;
  drawQr(enhanced ? result.payment_qr : result.qr);
  set("address-text", displayedAddress);
  set("evm-address-text", enhanced ? alias : "");
  set("receive-network-scope", translate(latest.network.scope === "financial" ? "financialScope" : "researchScope"));
  get("evm-address-details").hidden = !enhanced;
  get("copy-legacy-address").hidden = !enhanced;
  get("address-result").hidden = false;
});
action("copy-address", async () => {
  requireReceiveAddress();
  await navigator.clipboard.writeText(displayedAddress);
  notice(translate("copiedAddress"));
});
action("copy-legacy-address", async () => {
  requireReceiveAddress();
  await navigator.clipboard.writeText(legacyReceiveAddress);
  notice(translate("copiedAddress"));
});
action("save-qr", () => {
  requireReceiveAddress();
  const link = document.createElement("a");
  link.download = "sovereign-receive.png";
  link.href = get("address-qr").toDataURL("image/png");
  link.click();
});
register("receive-form", async input => {
  const result = await rpc("receive", {account:input.get("account"),vault:input.get("vault")});
  card = result.card;
  get("receive-result").hidden = false;
  set("receive-status", translate(result.active ? "cardActive" : "cardPending"));
  set("receive-id", card.account);
});
action("copy-id", async () => { await navigator.clipboard.writeText(card.account); notice(translate("copied")); });
action("export-card", () => download("sovereign-receive.json", card));
action("older-activity", () => loadActivity(true));
action("sync-archive", async () => {
  await rpc("sync-archive", {});
  await loadActivity();
  notice(translate("archiveChecked"));
});
function clearVerification() {
  ++verificationRequest;
  get("verify-result").hidden = true;
  set("verify-result", "");
}
get("transaction-id").addEventListener("input", clearVerification);
register("verify-form", input => verifyTransaction(input.get("id")));
async function verifyTransaction(id, expectedBlock) {
  clearVerification();
  notice("");
  const generation = verificationRequest, account = selected, chain = latest?.chain_id;
  if (!chain) throw new Error(translate("historyFailed"));
  const current = () => generation === verificationRequest && selected === account &&
    latest?.chain_id === chain && get("transaction-id").value === id;
  let result;
  try {
    result = await rpc("verify", {id, chain_id:chain}, current);
  } catch (error) {
    if (current()) throw error;
    return;
  }
  if (!current()) return;
  const certificate = result.certificate;
  if ((expectedBlock && certificate?.block_id !== expectedBlock) ||
      (certificate && (certificate.id !== id || certificate.chain_id !== chain || certificate.state !== "verified"))) {
    throw new Error(translate("historyFailed"));
  }
  const output = [result.certificate
    ? translate("verified") + " · " + translate("height") + " " + number(result.certificate.height) + " · " + result.certificate.block_id
    : translate("receiptPending")];
  if (result.gateway_report) output.push(translate("gatewayStatus") + " · " + result.gateway_report);
  set("verify-result", output.join("  "));
  get("verify-result").hidden = false;
}
register("create-form", async input => {
  if (input.get("password") !== input.get("repeat")) throw new Error(translate("equalPass"));
  await rpc("create", {name:input.get("name"),password:encoded(input.get("password"))});
  await refresh();
  notice(translate("vaultCreated"));
});
register("new-account-form", async input => {
  if (input.get("password") !== input.get("repeat")) throw new Error(translate("equalPass"));
  const opened = await rpc("open-account", {name:input.get("name"),password:encoded(input.get("password"))});
  newCard = opened.card;
  await switchAccount(opened.name);
  get("new-card-save").hidden = false;
  notice(translate("savedAccount"));
});
action("new-card-save", () => download("sovereign-receive.json", newCard));
function clearUpdateReview() {
  updateCheck++;
  verifiedUpdate = null;
  get("install-update").hidden = true;
  get("update-result").hidden = true;
}
get("update-mirror").addEventListener("input", clearUpdateReview);
action("check-update", async () => {
  const input = get("update-mirror");
  if (!input.reportValidity()) return;
  clearUpdateReview();
  const check = updateCheck, mirror = input.value.trim();
  get("update-result").hidden = false;
  set("update-result", translate("updateChecking"));
  const result = await rpc("check-update", mirror ? {mirror} : {});
  if (check !== updateCheck) return;
  verifiedUpdate = result.update;
  get("install-update").hidden = !verifiedUpdate;
  set("update-result", verifiedUpdate
    ? translate("updateQualified") + " " + number(verifiedUpdate.sequence) + " · " + verifiedUpdate.source.slice(0, 12)
      + (verifiedUpdate.mirror ? " · " + verifiedUpdate.mirror : "")
    : translate("updateNone"));
});
action("install-update", async () => {
  if (!verifiedUpdate) return;
  const {approval, mirror} = verifiedUpdate;
  clearUpdateReview();
  const check = updateCheck;
  await rpc("install-update", mirror ? {approval, mirror} : {approval});
  if (check !== updateCheck) return;
  get("update-result").hidden = false;
  set("update-result", translate("updateOpened"));
});
action("check-backup", async () => {
  const password = get("restore-pass");
  const file = get("backup-file");
  if (!file.reportValidity() || !password.reportValidity()) return;
  const context = latest?.verified && latest.account?.active && latest.account.id === selected
    ? {account:latest.account.id,chain_id:latest.chain_id} : {account:null,chain_id:null};
  const secret = encoded(password.value);
  notice("");
  try {
    const result = await rpc("check-backup", {backup:await readFile(file.files[0]),password:secret,...context});
    const label = result.account ? ` ${result.account} · ${translate("backupHeight")} ${number(result.height)}` : "";
    notice(translate(`backup_${result.status}`) + label, result.status === "mismatch");
  } finally {
    password.value = "";
  }
});
register("restore-form", async input => {
  await rpc("restore", {name:input.get("name"),backup:await readFile(get("backup-file").files[0]),
                       password:encoded(input.get("password"))});
  await refresh();
  notice(translate("vaultRestored"));
});
register("backup-form", async input => download("sovereign-encrypted-backup.json", await rpc("backup", {name:input.get("vault")})));
register("migration-form", input => prepare(input.get("operation"),
  input.get("operation") === "clear_recovery" ? {} : {vault:input.get("vault")}));
register("import-form", async () => {
  const request = await readFile(get("request-file").files[0]);
  openReview(request, await rpc("inspect", {request}));
});
function recordFragments(key,data) {
  localFragments.set(key, data.fragments);
  get("approved-result").hidden = true;
  get("export-fragments").disabled = false;
  get("assemble").disabled = false;
  notice(translate("signedFragments"));
}
register("sign-form", async input => {
  const purpose = input.get("purpose"), current = draft;
  const data = await rpc("sign", {request:current.request,approval:current.review.approval,
    credentials:[{purpose,vault:input.get("vault"),password:encoded(input.get("password"))}]});
  if (draft === current) recordFragments(purpose,data);
});
register("device-sign-form", async input => {
  const purpose = input.get("purpose"), algorithm = input.get("algorithm"), current = draft;
  const data = await rpc("sign-device", {request:current.request,approval:current.review.approval,purpose,algorithm});
  if (draft === current) recordFragments(`device:${purpose}:${algorithm}`,data);
});
get("fragment-file").addEventListener("change", event => {
  get("assemble").disabled = !event.target.files.length && !localFragments.size;
});
action("export-request", () => download("sovereign-unsigned-request.json", draft.request));
action("export-fragments", () => {
  const collected = [...localFragments.values()].flatMap(value => JSON.parse(value));
  download("sovereign-signed-fragments.json", collected);
});
action("assemble", async () => {
  const paths = [...get("fragment-file").files];
  if (paths.length + localFragments.size > 4) throw new Error(translate("validFile"));
  const fragments = [...localFragments.values(), ...await Promise.all(paths.map(readFile))];
  signed = await rpc("assemble", {request:draft.request,approval:draft.review.approval,fragments});
  set("approved-id", signed.id);
  get("approved-result").hidden = false;
  notice(translate(latest?.gateway ? "assembled" : "offline"));
});
action("export-envelope", () => download("sovereign-signed-transaction.json", signed.envelope));
action("submit-envelope", async () => {
  const result = await rpc("submit", {envelope:signed.envelope});
  clearVerification();
  get("transaction-id").value = signed.id;
  dialog.close();
  location.hash = "activity";
  await refresh();
  await new Promise(resolve => setTimeout(resolve, 0));
  notice(translate(deliveryMessage(result.delivery)), false, "notice");
});
action("close-review", () => dialog.close());
dialog.addEventListener("close", () => {
  draft = null;
  signed = null;
  localFragments.clear();
  get("sign-password").value = "";
});
get("language").addEventListener("click", () => {
  language = language === "en" ? "fr" : "en";
  localStorage.setItem("sovereign-language", language);
  applyLocale();
});
window.addEventListener("hashchange", route);
get("account-id").value = selected;
applyLocale();
route();
refresh().then(() => {
  if (location.hash === "#activity") return loadActivity();
}).catch(error => {notice(error.message || translate("historyFailed"), true);});
window.setInterval(() => {
  if (!document.hidden && document.hasFocus() && !dialog.open && ["#settings","#overview"].includes(location.hash)) {
    syncNetwork(false).catch(() => undefined);
  }
}, 45000);
