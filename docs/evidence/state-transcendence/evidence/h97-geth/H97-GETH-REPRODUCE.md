# Exact h97 Geth reference replay

The source projection authenticates the public h57 and h92 pins, verifies every native certificate to h97 from original genesis and enumerates the exact h96 authenticated storage leaves. It saves the authorized h97 message, archived receipt, and expected post-state. The EVM projection debits the exact signed gas reservation from the payer before executing the message, matching the native execution boundary. Native fees, signature policy and consensus remain in the native certificate evidence.

The pinned standalone Geth message runner executes the call with the exact input, native actor address, prestate nonce, unsigned message gas cap, mapped numeric chain ID and certified time. Its genesis runner requires block number 0 and cannot model the arbitrary native historical-block-hash provider. The trace compares every exercised environment field and refuses a claim of exact parity if the actual call relies on an unmapped field. The code comparison reconstructs each emitted log from the raw opcode memory and call depth, distinguishing contract calls from inherited emitters in delegate calls.

## Run

Use the exact clean source of the certified forward experiment and the pinned Python Prague environment. All archive inputs are public.

```sh
python -B project-h96.py --source /absolute/native-ad1c1aa2 \
  --evidence /absolute/frozen-forward/certified \
  --output /tmp/h96-h97-native-projection.json
python -B h97-geth-compare.py --geth /absolute/pinned/evm \
  --projection /tmp/h96-h97-native-projection.json \
  --output /tmp/exact-h97-geth
```

The output preserves the Geth prestate, raw return/state dump and full trace in gzip form. The summary records the actual context opcodes, recorded outcome, message-gas and event comparisons, authenticated native tips, and the raw digests.

## Vérification en français

Le premier script authentifie les certificats natifs jusqu’à h97 et reconstruit exactement l’état h96. Le second compare le résultat, le gaz et tous les événements EVM avec la même demande de participation et les mêmes entrées. Les traces montrent quelles données de l’environnement étaient effectivement utilisées. La comparaison n’attribue à Geth aucune signature ou autorité native.

## Observed result

All native certificates from genesis through h97 replayed to the retained historical ancestry and the h96/h97 commitments. The exact h97 application to funded Job 3 succeeded on both engines, using 213,863 message gas in each. The return payload is empty. The three emitted logs match exact address, topics and data, and the complete post-execution contract world matches. The original Manager expands from 95 to 101 populated slots. The only clock or block-context opcode observed in the EVM execution was TIMESTAMP, and its observed value was the exact certified 1,740,013,468.

A separate public adapter probe confirmed that transmitting a nonzero genesis block number is rejected by this Geth CLI. The scored h97 trace never observes NUMBER, BLOCKHASH, or another field with an unmapped value. Both the compatible and refused probe results are retained in the small adapter-probe JSON.

A second Geth run reproduced the projection, complete output state and all 2,608 structured opcode and result records byte for byte. The raw stderr digests differ on four lines of Geth wall-clock diagnostic text. The summary provides both the individual raw trace digest and the reproducible structured trace digest.
