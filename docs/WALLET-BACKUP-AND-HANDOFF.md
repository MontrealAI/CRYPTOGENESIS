# Check backups and transfer proposals

These instructions cover the wallet built from source after RC.12. For the published RC.12 packages, use the installation and recovery guide. [RC.12 wallet guide](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/WALLET-EN.md)

1. In **Vault**, download the encrypted backup of each vault you need. Keep two copies on separate media and store the passphrase separately.
2. Before replacing a device, open your local wallet and use **Vault → Check backup** with the file and passphrase. This authenticates the backup and checks both native key pairs without creating a vault.
3. To check what the keys currently authorize, sync the network and select the account in **Overview** first. The result identifies the account and certified block and confirms whether the keys meet its spending or recovery policy. An offline check covers the file and keys. After a rotation or recovery, check a fresh backup against the new policy.
4. Keep the original vault until the restored vault has been verified. Use **Restore encrypted backup** with a new local vault name to restore.

In **Send → Import a transfer proposal**, select the JSON file or scan its QR image. A compatible application encodes the same unsigned JSON in the QR. Compare the account, recipient, amount and fee with a separate trusted source before signing. Use your local wallet for the approval.

## Vérifier les sauvegardes et les propositions de transfert

Ces instructions visent le portefeuille compilé à partir du code source après la RC.12. Pour les paquets RC.12 publiés, consultez le guide d’installation et de récupération. [Guide RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/WALLET-FR.md)

1. Dans **Coffre**, téléchargez la sauvegarde chiffrée de chaque coffre à conserver. Gardez deux copies sur des supports distincts et rangez la phrase secrète à part.
2. Avant de changer d’appareil, ouvrez votre portefeuille local et choisissez **Coffre → Vérifier la sauvegarde**. Sélectionnez le fichier et entrez sa phrase secrète. Le portefeuille authentifie la sauvegarde et vérifie les deux paires de clés natives sans créer de coffre.
3. Pour connaître les droits associés à la sauvegarde, synchronisez le réseau et sélectionnez le compte dans **Vue d’ensemble**. Le résultat indique le compte et le bloc certifié et précise si les clés répondent à sa politique de dépense ou de récupération. Hors connexion, le contrôle couvre le fichier et les clés. Après un renouvellement ou une récupération, vérifiez une nouvelle sauvegarde selon la nouvelle politique.
4. Conservez le coffre d’origine jusqu’à la vérification du coffre restauré. Pour restaurer la sauvegarde, choisissez **Restaurer une sauvegarde chiffrée** et entrez un nouveau nom local.

Dans **Envoyer → Importer une proposition de transfert**, sélectionnez le fichier JSON ou lisez l’image du code QR. Une application compatible encode le même document JSON non signé dans le code QR. Comparez le compte, le destinataire, le montant et les frais avec une source de confiance distincte avant de signer. Donnez votre accord dans votre portefeuille local.
