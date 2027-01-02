"""Private local TEST review launcher. No server, network, browser signing or submission.

The graphical approval delegates to the existing native signer, which replays
and rechecks all inputs and obtains the local vault passphrase through a TTY.
The read-only HTML card is a portable fallback, never an approval authority.
"""
from argparse import ArgumentParser
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import html,json,os,stat,sys
from cryptogenesis.codec import canonical,loads,MAX_BYTES
from cryptogenesis import ledger as L, strategic_allocation_research as S
from qualification import strategic_control_review as R, strategic_control_sign as P
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto

SCHEMA="sovereign.private-local-strategic-test-launcher.v1"
STR={
"en":{"title":"Strategic control Ω · private TEST","guard":"Unadopted research alternative · valueless TEST only · no entitlement or submission",
"readback":"Exact native review independently reproduced locally","authority":"Authority remains unestablished; native role signatures and qualified adoption are separate.",
"review":"1 · Review the exact native packet and funding","role":"2 · Confirm your enrolled role and purpose",
"approve":"3 · I reviewed the complete exact packet and approve this one local TEST operation",
"sign":"Continue to the protected local vault","assemble":"Verify and assemble locally","cancel":"Cancel · no approval",
"done":"Detached local output independently read back and verified. No submission.","hold":"HOLD · nothing submitted. A detached local output may exist; verify readback before retrying.",
"commit":"Exact review commitment","transcript":"Native signing transcript SHA-256","summary":"Review summary",
"open":"Proposed opening · not a signed Genesis","award":"Discretionary TEST award · no service promise","reserve":"Earned service reservation · not a transfer",
"head":"Prior certified head (original TEST chain)","funded":"Matched funding atoms","residual":"Residual ceiling / required atoms",
"role_label":"Enrolled role and purpose","portable":"Read-only graphical card. It cannot sign, authorize or submit. Return to your trusted local signer.",
"output":"New local file","path":"Private local case","choose":"Choose a local case manifest",
"receipt":"Verified local detached output","receipt_guard":"Local verification only · not a certified block, blockchain finality, legal authority or submission.","no_input":"No secrets in this window. The passphrase is requested only by the existing local signer in your terminal.",
"changed":"Input changed after graphical review; operation refused.","verify":"Native cryptographic readback","no_role":"Assembly requires separately detached role signatures. It does not seek a vault passphrase."},
"fr":{"title":"Contrôle stratégique Ω · TEST privé","guard":"Alternative de recherche non adoptée · TEST sans valeur · aucun droit ni soumission",
"readback":"Demande native exacte reproduite et vérifiée localement","authority":"L’autorité demeure non établie; les signatures de rôles et l’adoption qualifiée sont distinctes.",
"review":"1 · Examiner la demande native exacte et le financement","role":"2 · Confirmer votre rôle inscrit et la finalité",
"approve":"3 · J’ai examiné la demande exacte complète et j’approuve cette seule opération TEST locale",
"sign":"Accéder au coffre local protégé","assemble":"Vérifier et assembler localement","cancel":"Annuler · aucune approbation",
"done":"Sortie locale détachée relue et vérifiée indépendamment. Aucune soumission.","hold":"SUSPENDU · aucune soumission. Une sortie locale détachée peut exister; vérifier sa relecture avant de réessayer.",
"commit":"Engagement exact de la demande","transcript":"SHA-256 de la transcription native à signer","summary":"Résumé de la demande",
"open":"Ouverture proposée · aucune Genèse signée","award":"Attribution TEST discrétionnaire · aucune promesse de service","reserve":"Réservation pour service acquis · aucun transfert",
"head":"Dernier état certifié (chaîne TEST originale)","funded":"Financement compensé (atomes)","residual":"Résiduel maximal ou requis (atomes)",
"role_label":"Rôle inscrit et finalité","portable":"Fiche graphique en lecture seule. Elle ne signe, n’autorise et ne soumet rien. Revenir au signataire local de confiance.",
"output":"Nouveau fichier local","path":"Dossier local privé","choose":"Choisir un manifeste local",
"receipt":"Sortie locale détachée vérifiée","receipt_guard":"Vérification locale seulement · ni bloc certifié, ni finalité de chaîne, ni autorité juridique, ni soumission.","no_input":"Aucun secret dans cette fenêtre. Le signataire local existant demande la phrase secrète uniquement dans votre terminal.",
"changed":"Donnée modifiée après examen graphique; opération refusée.","verify":"Relecture cryptographique native","no_role":"L’assemblage requiert des signatures de rôles détachées distinctes. Aucune phrase secrète du coffre n’est demandée."}}
PURPOSES={
"en":{"founder-strategic-assent":"Founder strategic assent","personal-opening-consent":"Personal opening consent","executor-opening-consent":"Executor opening consent","independent-review":"Independent review","validator-opening-consent":"Validator opening consent","opening-recipient-consent":"Opening recipient consent","operator-execution":"Operator execution","recipient-assent":"Recipient assent","funding-assent":"Funding assent","governor-approval":"Governor approval"},
"fr":{"founder-strategic-assent":"Assentiment stratégique du Fondateur","personal-opening-consent":"Consentement à l'ouverture personnelle","executor-opening-consent":"Consentement de l'exécuteur","independent-review":"Examen indépendant","validator-opening-consent":"Consentement du validateur","opening-recipient-consent":"Consentement du destinataire","operator-execution":"Exécution opérationnelle","recipient-assent":"Assentiment du destinataire","funding-assent":"Assentiment au financement","governor-approval":"Approbation du Gouverneur"}}

def read(path,*,private=False):
    p=Path(path)
    R.require(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"exact absolute local paths only")
    with os.fdopen(os.open(p,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)),"rb") as f:
        info=os.fstat(f.fileno())
        R.require(stat.S_ISREG(info.st_mode) and info.st_size<=MAX_BYTES,"bounded regular local file required")
        if private:R.require(info.st_uid==os.getuid() and info.st_mode&0o777==0o600,"unexpected output custody")
        return loads(f.read(MAX_BYTES+1))

def private_dir(path):
    p=Path(path)
    R.require(p.is_absolute() and p.resolve()==p and p.is_dir(),"exact local directory required")
    info=p.stat()
    R.require(info.st_uid==os.getuid() and not info.st_mode&0o077,"owner-only local directory required")
    return p

def write_private(path,data):
    p=Path(path);private_dir(p.parent)
    R.require(not p.is_symlink(),"no symlinks")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    try:
        with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    except BaseException:
        try:p.unlink()
        except OSError:pass
        raise

def case_manifest(path):
    private_dir(path.parent)
    m=read(path)
    common={"schema","mode","review","draft","genesis","source_pins","terms"}
    specific={"roles","genesis_sha256"} if m.get("mode")=="opening" else {"head","seals"}
    R.require(m.get("schema")==SCHEMA and m.get("mode") in ("opening","later"),"unqualified case type")
    R.require(set(m)==common|specific,"unexpected case fields")
    # No secret, command, URL, shell, vault, automatic output or response path is admitted.
    for k in (common|specific)-{"schema","mode","genesis_sha256"}:
        v=m[k]
        R.require(type(v) is str and Path(v).is_absolute() and Path(v).resolve()==Path(v),"local exact path required")
    return m

@dataclass
class Session:
    manifest:dict
    review:dict
    approved:str
    role_map:dict
    context:list
    kwargs:dict

@contextmanager
def verified_case(path,crypto=None):
    m=case_manifest(path);crypto=crypto or StandardCrypto()
    reviewed,draft,genesis,pins,terms=[read(m[k]) for k in ("review","draft","genesis","source_pins","terms")]
    history=None
    try:
        if m["mode"]=="opening":
            roles=read(m["roles"]);kw=dict(expected_genesis_sha256=m["genesis_sha256"],source_pins=pins)
            fresh=R.opening(draft,genesis,roles,terms,**kw)
            rmap=P.prior_roles(genesis,fresh["body"]);context=[reviewed,draft,genesis,roles,terms]
            kw["crypto"]=crypto
        else:
            head=read(m["head"])
            seals=Path(m["seals"]);R.require(seals.is_dir(),"retained local seals required")
            history=NativeHistory(genesis,head["chain_id"],lambda h:read(seals/f"seal-{h}.json"),backend=crypto)
            ledger,_=history.advance(head["height"],head["block_id"])
            kw=dict(expected_head=head,source_pins=pins);fresh=R.later(draft,ledger,terms,**kw)
            rmap=P.later_roles(ledger,fresh["body"]);context=[reviewed,draft,ledger,terms]
        R.verify_exact(reviewed,fresh)
        yield Session(m,fresh,P.confirmation(fresh),rmap,context,kw)
    finally:
        if history is not None:history.close()

def summary(s,lang):
    t=STR[lang];c=s.review["context"]
    kind=c["kind"]
    rows=[(t["summary"],t[{"proposed-opening":"open","award":"award","reserve":"reserve"}[kind]])]
    if kind=="proposed-opening":
        rows.append(("Genesis SHA-256",c["genesis_sha256"]))
    else:
        rows.extend([(t["head"],str(c["head"]["height"])+" · "+c["head"]["block_id"]),
            (t["funded"],c["matched_atoms"]),(t["residual"],c["residual_atoms"])])
    rows.extend([(t["commit"],s.approved),(t["transcript"],s.review["native_transcript_sha256"]),
                 (t["authority"],c["native_validation"])])
    return rows

def render_card(s,lang):
    e=lambda v:html.escape(str(v),quote=True)
    t=STR[lang]
    rows="".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k,v in summary(s,lang))
    roles="".join(f"<li>{e(role)} · {e(PURPOSES[lang].get(purpose,purpose))} <code>{e(purpose)}</code></li>" for role,purpose in sorted(s.role_map.items()))
    exact=e(json.dumps(s.review,ensure_ascii=False,indent=2,sort_keys=True))
    return f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';form-action 'none';base-uri 'none'"><meta name="referrer" content="no-referrer"><title>{e(t["title"])}</title><style>
*{{box-sizing:border-box}} body{{margin:0;background:#130e23;color:#f9f5e9;font:16px/1.6 system-ui,sans-serif}}main{{max-width:850px;padding:32px 19px;margin:auto}}h1{{font-size:clamp(26px,7vw,42px);line-height:1.1;color:#f4cb75}}.flag{{border-left:4px solid #f4cb75;background:#29213b;padding:14px}} section{{margin:32px 0;border:1px solid #605073;border-radius:16px;padding:22px;background:#20172f}}h2{{color:#f4cb75}}dl div{{padding:12px 0;border-bottom:1px solid #605073}}dt{{font-weight:bold}}dd{{margin:0;overflow-wrap:anywhere}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#0e0b17;padding:14px;font:13px/1.7 monospace}}li{{overflow-wrap:anywhere}}code{{color:#e8c47d}}summary{{font-weight:bold}}
</style></head><body><main><h1>{e(t["title"])}</h1><p class="flag">{e(t["guard"])}</p><p>{e(t["portable"])}</p><section><h2>{e(t["readback"])}</h2><dl>{rows}</dl></section><section><h2>{e(t["role_label"])}</h2><ul>{roles}</ul></section><section><h2>{e(t["review"])}</h2><pre>{exact}</pre></section><p>{e(t["no_input"])}</p></main></body></html>'''.encode()

def protected_arguments(s,operation,role,purpose,vault,name,responses,output):
    args=[operation,s.manifest["mode"]]
    for k in ("review","draft","genesis","source_pins","terms"):
        args+=["--"+k.replace("_","-"),s.manifest[k]]
    for k in (("roles","genesis_sha256") if s.manifest["mode"]=="opening" else ("head","seals")):
        args+=["--"+k.replace("_","-"),s.manifest[k]]
    args+=["--approved",s.approved,"--output",str(output)]
    private_dir(output.parent);R.require(not output.exists() and not output.is_symlink(),"new output required")
    if operation=="sign":
        R.require(type(role) is str and type(purpose) is str and s.role_map.get(role)==purpose and vault and name,"explicit local enrolled role and vault required")
        private_dir(vault)
        from cryptogenesis.wallet_sdk import Vault
        crypto=s.kwargs["crypto"] if s.manifest["mode"]=="opening" else s.context[2].crypto
        policy=P._prior_policy(s.context[2],role,crypto) if s.manifest["mode"]=="opening" else S._role_policy(s.context[2].genesis,s.context[2].state,role)
        R.require(Vault(vault,crypto)._read(name)["keys"]==policy["keys"],"encrypted local vault metadata does not match enrolled role")
        args+=["--role",role,"--purpose",purpose,"--vault",str(vault),"--name",name]
    else:
        R.require(operation=="assemble" and responses,"exact detached responses required")
        read(responses);args+=["--responses",str(responses)]
    return args

def verify_output(s,operation,output,role,purpose,responses):
    record=read(output,private=True)
    if operation=="sign":
        R.require(record["role"]==role and record["purpose"]==purpose,"unexpected detached role")
        if s.manifest["mode"]=="opening":
            L._object(record,{"schema","review","role","purpose","signatures"},"detached prior response")
            R.require(record["schema"]==P.RECEIPT and record["review"]==s.approved,"incorrect exact prior response")
            P._verify_prior(s.context[2],role,record["signatures"],S.prior_message(s.review["body"]),s.kwargs["crypto"])
        else:
            P._responses(ledger=s.context[2],roles=s.role_map,review_id=s.approved,
                transcript=L.tx_message(s.review["body"]),responses=[record])
    else:
        fn=P.assemble_opening if s.manifest["mode"]=="opening" else P.assemble_later
        expected=fn(*s.context,**s.kwargs,approved=s.approved,responses=read(responses))
        R.require(canonical(record)==canonical(expected),"assembled package readback mismatch")
    return sha256(canonical(record)).hexdigest()

def execute_approved(case,approved,operation,role,purpose,vault,name,responses,output,*,signer=P.main,crypto=None,receipt_card=None,lang="en"):
    # Reproduce again after GUI closes. The existing signer replays once more
    # before custody, and readback independently validates the precise output.
    with verified_case(case,crypto) as s:
        R.require(approved==s.approved,"case changed after visual review")
        args=protected_arguments(s,operation,role,purpose,vault,name,responses,output)
        result=signer(args)
        R.require(result==0,"protected signer did not finish")
        result=verify_output(s,operation,output,role,purpose,responses)
        if receipt_card is not None:
            write_private(receipt_card,render_receipt(s,operation,result,role,purpose,lang))
        return result

def render_receipt(s,operation,pin,role,purpose,lang):
    # Only called after independently verified output; the record is not a consensus receipt.
    t=STR[lang];e=lambda v:html.escape(str(v),quote=True)
    labels=[(t["commit"],s.approved),("SHA-256 · canonical local output",pin),
        (t["role_label"],(role+" · "+purpose) if operation=="sign" else "—")]
    detail="".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k,v in labels)
    return f"""<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';form-action 'none';base-uri 'none'"><title>{e(t["receipt"])}</title><style>body{{background:#130e23;color:#f9f5e9;max-width:730px;margin:auto;padding:28px;font:16px/1.6 system-ui}}h1{{color:#f4cb75}}dd{{overflow-wrap:anywhere;margin:0 0 18px}}dt{{font-weight:bold}}</style><h1>{e(t["receipt"])}</h1><p>{e(t["done"])}</p><p>{e(t["receipt_guard"])}</p><p>{e(t["guard"])}</p><dl>{detail}</dl><p>{e(t["authority"])}</p></html>""".encode()

def graphical_review(s,lang,operation,role,purpose):
    import tkinter as tk
    from tkinter import ttk
    t=STR[lang];root=tk.Tk();root.title(t["title"]);root.geometry("900x780");root.minsize(520,540)
    root.configure(background="#130e23");style=ttk.Style(root);style.theme_use("clam")
    style.configure("TFrame",background="#130e23");style.configure("TLabel",background="#130e23",foreground="#f9f5e9",font=("TkDefaultFont",12))
    style.configure("TCheckbutton",background="#130e23",foreground="#f9f5e9")
    style.configure("Title.TLabel",font=("TkDefaultFont",19,"bold"),foreground="#f4cb75")
    box=ttk.Frame(root,padding=16);box.pack(fill="both",expand=True)
    ttk.Label(box,text=t["title"],style="Title.TLabel").pack(anchor="w")
    ttk.Label(box,text=t["guard"],wraplength=780).pack(anchor="w",pady=5)
    ttk.Label(box,text=t["readback"],style="Title.TLabel").pack(anchor="w",pady=(8,2))
    ttk.Label(box,text=t["review"]).pack(anchor="w")
    viewer=tk.Text(box,wrap="word",background="#211833",foreground="#fbf3e1",insertbackground="#f4cb75",height=18,font=("TkFixedFont",10))
    scroll=ttk.Scrollbar(box,orient="vertical",command=viewer.yview);viewer.configure(yscrollcommand=scroll.set)
    pane=ttk.Frame(box);pane.pack(fill="both",expand=True)
    viewer.pack(in_=pane,side="left",fill="both",expand=True);scroll.pack(in_=pane,side="right",fill="y")
    viewer.insert("1.0","\n\n".join(k+"\n"+v for k,v in summary(s,lang))+"\n\n"+json.dumps(s.review,ensure_ascii=False,indent=2,sort_keys=True));viewer.configure(state="disabled")
    label=(role+" · "+PURPOSES[lang].get(purpose,purpose)+" ("+purpose+")") if operation=="sign" else t["no_role"]
    ttk.Label(box,text=t["role"]+"\n"+label,wraplength=780).pack(anchor="w",pady=5)
    checked=tk.BooleanVar(value=False);result=[False]
    ttk.Checkbutton(box,text=t["approve"],variable=checked).pack(anchor="w")
    ttk.Label(box,text=t["no_input"],wraplength=780).pack(anchor="w",pady=3)
    buttons=ttk.Frame(box);buttons.pack(fill="x")
    def finish():
        if checked.get():result[0]=True;root.destroy()
    action=ttk.Button(buttons,text=t[operation],command=finish,state="disabled")
    action.pack(side="right",padx=5);ttk.Button(buttons,text=t["cancel"],command=root.destroy).pack(side="right")
    checked.trace_add("write",lambda *_:action.configure(state="normal" if checked.get() else "disabled"))
    root.protocol("WM_DELETE_WINDOW",root.destroy);root.mainloop()
    return result[0]

def choose_local_case(lang):
    import tkinter as tk
    from tkinter import filedialog,simpledialog,messagebox,ttk
    t=STR[lang];root=tk.Tk();root.withdraw()
    try:
        case=filedialog.askopenfilename(parent=root,title=t["choose"],filetypes=[("JSON","*.json")])
        if not case:return None
        case=Path(case)
        with verified_case(case) as s:
            # Display only verified enrolled role names and purpose; no keys.
            sign_mode=messagebox.askyesnocancel(t["title"],t["sign"]+"?\n\n"+t["assemble"]+" = "+("Non" if lang=="fr" else "No"),parent=root)
            if sign_mode is None:return None
            action="sign" if sign_mode else "assemble"
            args=["--case",str(case),"--lang",lang,"--action",action]
            if sign_mode:
                choices=sorted(s.role_map);selection=tk.StringVar(value="")
                d=tk.Toplevel(root);d.title(t["role_label"]);d.deiconify()
                ttk.Label(d,text=t["role_label"]).pack(padx=12,pady=8)
                combo=ttk.Combobox(d,state="readonly",textvariable=selection,values=[r+" · "+PURPOSES[lang].get(s.role_map[r],s.role_map[r]) for r in choices],width=55)
                combo.pack(padx=12,pady=8)
                selected=[None]
                def accept():
                    if combo.current()>=0:selected[0]=choices[combo.current()];d.destroy()
                ttk.Button(d,text=t["sign"],command=accept).pack(padx=12,pady=6)
                ttk.Button(d,text=t["cancel"],command=d.destroy).pack(padx=12,pady=6)
                d.grab_set();root.wait_window(d)
                if not selected[0]:return None
                role=selected[0];purpose=s.role_map[role]
                v=filedialog.askopenfilename(parent=root,title=t["no_input"],filetypes=[("Encrypted TEST vault","*.json")])
                if not v:return None
                v=Path(v);args+=["--role",role,"--purpose",purpose,"--vault",str(v.parent),"--name",v.stem]
            else:
                r=filedialog.askopenfilename(parent=root,title=t["no_role"],filetypes=[("Detached responses","*.json")])
                if not r:return None
                args+=["--responses",r]
            output=filedialog.asksaveasfilename(parent=root,title=t["output"],defaultextension=".json")
            if not output:return None
            args+=["--output",output]
            return args
    finally:root.destroy()

def main(argv=None):
    p=ArgumentParser(description=__doc__)
    p.add_argument("--interactive",action="store_true");p.add_argument("--case",type=Path);p.add_argument("--lang",choices=STR,default="en")
    p.add_argument("--action",choices=("card","sign","assemble","readback"))
    p.add_argument("--readback-kind",choices=("sign","assemble"))
    for k in ("output","vault","responses","receipt-card"):p.add_argument("--"+k,type=Path)
    for k in ("role","purpose","name"):p.add_argument("--"+k)
    a=p.parse_args(argv);t=STR[a.lang]
    try:
        if a.interactive:
            R.require(not a.case and not a.action and not a.output and not a.role and not a.purpose and not a.vault and not a.name and not a.responses and not a.receipt_card and not a.readback_kind,"interactive selection cannot mix case flags")
            R.require(sys.stdin.isatty() and sys.stderr.isatty(),"trusted local interactive terminal required")
            flags=choose_local_case(a.lang)
            return main(flags) if flags else 1
        R.require(a.case and a.action and a.output is not None,"new owner-only local output required")
        with verified_case(a.case) as s:
            if a.action=="card":
                write_private(a.output,render_card(s,a.lang));return 0
            if a.action=="readback":
                R.require(a.readback_kind and a.receipt_card,"explicit existing output kind and new private receipt card required")
                if a.readback_kind=="sign":R.require(s.role_map.get(a.role)==a.purpose and a.role,"exact enrolled role required")
                else:R.require(a.responses,"exact responses required for assembly readback")
                pin=verify_output(s,a.readback_kind,a.output,a.role,a.purpose,a.responses)
                write_private(a.receipt_card,render_receipt(s,a.readback_kind,pin,a.role,a.purpose,a.lang))
                print(t["done"]);return 0
            R.require(sys.stdin.isatty() and sys.stderr.isatty(),"trusted local interactive terminal required")
            protected_arguments(s,a.action,a.role,a.purpose,a.vault,a.name,a.responses,a.output)
            approval=s.approved
            if a.receipt_card is not None:
                private_dir(a.receipt_card.parent);R.require(not a.receipt_card.exists() and not a.receipt_card.is_symlink(),"new readback card required")
            if not graphical_review(s,a.lang,a.action,a.role,a.purpose):print(t["cancel"]);return 1
        if execute_approved(a.case,approval,a.action,a.role,a.purpose,a.vault,a.name,a.responses,a.output,receipt_card=a.receipt_card,lang=a.lang):
            print(t["done"]);return 0
    except (ValueError,OSError,KeyError,TypeError,RuntimeError):
        print(t["hold"],file=sys.stderr);return 2
    except Exception:
        # GUI startup failure is a safe refusal, never silent CLI fallback.
        print(t["hold"],file=sys.stderr);return 2
    return 2

if __name__=="__main__":sys.exit(main())
