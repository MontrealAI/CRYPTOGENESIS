# Data catalogue · Catalogue des données

[Return to the edition · Retour à l’édition](README.md) · [Download hashes · Empreintes](SHA256SUMS.txt) · [All 181 members · Les 181 fichiers](inventory.sha256)

The links in the GitHub reading copy point here for large binary files stored inside the [original Millennium-v1.zip volume](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/index.html#collection) under “Download one volume”. For an unmerged revision, [assemble the ZIP from the same checkout](README.md). The complete edition itself links directly to each local file. After checking the outer digest, run the relevant command below next to the ZIP. All data columns, units and assumptions are described in the [methods](research/METHODS.md).

La copie de consultation sur GitHub renvoie ici pour les fichiers binaires volumineux de [l’archive Millennium-v1.zip](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/fr.html#collection) sous « Télécharger un volume ». Si la révision est encore à l’étude, [reconstituez l’archive dans cette même version du dépôt](README.md). L’édition complète renvoie directement aux fichiers locaux. Après vérification de l’empreinte globale, exécutez la commande voulue dans le répertoire de l’archive. La [méthode](research/METHODS.md) décrit les colonnes, les unités et les hypothèses.

<a id="abundant"></a>

## Abundance · Abondance

`research/data/abundant.csv.gz` · 4,726,356 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/abundant.csv.gz > abundant.csv.gz
echo "cde7f876a4e796de0e7c1ab33223acdb7d6dc999c74066db22b5da2f52b09e78  abundant.csv.gz" | sha256sum -c -
gzip -dc abundant.csv.gz > abundant.csv
~~~

<a id="annual"></a>

## Annual accounts · Comptes annuels

`research/data/annual.csv.gz` · 1,528,555 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/annual.csv.gz > annual.csv.gz
echo "6637cfeea956dd6e67442e4bef2e3afb6f8910ab657f8584ef3f9670b91cf559  annual.csv.gz" | sha256sum -c -
gzip -dc annual.csv.gz > annual.csv
~~~

<a id="capital-evidence"></a>

## Capital decisions · Décisions d’investissement

`research/data/capital-evidence.csv.gz` · 2,503,383 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/capital-evidence.csv.gz > capital-evidence.csv.gz
echo "13c4b8430de8f81bab437e51eace818031ebe23a46881a00d3dd5a9e1c74e9f8  capital-evidence.csv.gz" | sha256sum -c -
gzip -dc capital-evidence.csv.gz > capital-evidence.csv
~~~

<a id="correlated"></a>

## Shared failures · Défaillances corrélées

`research/data/correlated.csv.gz` · 4,761,074 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/correlated.csv.gz > correlated.csv.gz
echo "71ba757dda17677ca563b58c7800ca0b53c12b8b5eac6a36e0a91382d25b828f  correlated.csv.gz" | sha256sum -c -
gzip -dc correlated.csv.gz > correlated.csv
~~~

<a id="decline"></a>

## Contraction

`research/data/decline.csv.gz` · 4,115,688 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/decline.csv.gz > decline.csv.gz
echo "a6b3c1e36d066904db7a6412b38d2c5ebb19d1c3caba87270f635f13117e18ea  decline.csv.gz" | sha256sum -c -
gzip -dc decline.csv.gz > decline.csv
~~~

<a id="earlier"></a>

## Earlier takeoff · Décollage hâtif

`research/data/earlier.csv.gz` · 4,767,661 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/earlier.csv.gz > earlier.csv.gz
echo "66d3dd5799702563665bdf63ee9b66ce17b91569aa67fba55ff1af4fcee6efd9  earlier.csv.gz" | sha256sum -c -
gzip -dc earlier.csv.gz > earlier.csv
~~~

<a id="empty"></a>

## No demand · Aucune demande

`research/data/empty.csv.gz` · 582,727 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/empty.csv.gz > empty.csv.gz
echo "d9000e7b1b078c6078594d1047e524c79c373fba31966b479ba143a20200de52  empty.csv.gz" | sha256sum -c -
gzip -dc empty.csv.gz > empty.csv
~~~

<a id="fast"></a>

## Rapid takeoff · Décollage rapide

`research/data/fast.csv.gz` · 4,761,784 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/fast.csv.gz > fast.csv.gz
echo "d10d4d5b49bf5781eb3342993b8a91efcaf627402cc7279d50cc826029ef62b7  fast.csv.gz" | sha256sum -c -
gzip -dc fast.csv.gz > fast.csv
~~~

<a id="interrupted"></a>

## Repeated disruptions · Interruptions répétées

`research/data/interrupted.csv.gz` · 4,551,876 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/interrupted.csv.gz > interrupted.csv.gz
echo "d608af121b96ec749159fd5a25ea7df8ecdcd6191dd9dff613720dca6112e078  interrupted.csv.gz" | sha256sum -c -
gzip -dc interrupted.csv.gz > interrupted.csv
~~~

<a id="loss"></a>

## Archive lost · Archives perdues

`research/data/loss.csv.gz` · 1,848,749 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/loss.csv.gz > loss.csv.gz
echo "7d16bce58859f55c4196785b908c206bc044010e27e50ed6a3382dc3fc15ad03  loss.csv.gz" | sha256sum -c -
gzip -dc loss.csv.gz > loss.csv
~~~

<a id="noASI"></a>

## Stalled at AGI · Sans superintelligence

`research/data/noASI.csv.gz` · 2,872,677 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/noASI.csv.gz > noASI.csv.gz
echo "1f2710accda5aff8f7734659df2acae73c2448fdbd6392daef6385a5e6147583  noASI.csv.gz" | sha256sum -c -
gzip -dc noASI.csv.gz > noASI.csv
~~~

<a id="slow"></a>

## Slower progress · Progrès plus lents

`research/data/slow.csv.gz` · 4,831,447 bytes / octets

~~~sh
unzip -p Millennium-v1.zip research/data/slow.csv.gz > slow.csv.gz
echo "c38acbfa5c4f3a6478d6898d201dcdd8ef02bc509ff5b2aa11c9be4188a91fbd  slow.csv.gz" | sha256sum -c -
gzip -dc slow.csv.gz > slow.csv
~~~

<a id="proof"></a>

## Signed sample · Échantillon signé

`native/proof.zip` · 10,703,267 bytes / octets

[Direct download · Téléchargement direct](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/proof.zip) · [Verification · Vérification](native/README.md)

~~~sh
unzip -p Millennium-v1.zip native/proof.zip > proof.zip
echo "ca417575e59629c3c1f11e5533c5dc76956e8e20926b6ab208042b20d86e957b  proof.zip" | sha256sum -c -
~~~

