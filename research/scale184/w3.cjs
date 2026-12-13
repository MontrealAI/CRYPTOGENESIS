// Read only three externally pinned, flat historical tables.
const {readFileSync}=require('node:fs')
const {createHash}=require('node:crypto')
const pins={
    "phase.json": "498c5ca679a40ef6acb6d32e4cf5c07b633e1d1273e013ae204ba6693e994352",
    "steps.csv": "63b4be705ad3da5bf915d15d9938323e860e7609f7648cf0c8bc8e7e2b088ca3",
    "cost.csv": "ac6322d5b7cb997d26463e748c313fbc2aa0026410663259fa11966be5580447"
}
function audit(phase,steps,cost){
    function records(raw) {
        const [header,...lines]=raw.trim().split("\n").map(s=>s.split(","))
        return lines.map(line=>Object.fromEntries(header.map((h,i)=>[h,line[i]])))
    }
    const arms=records(cost).map(r=>({
        name:r.run, cpu_seconds_per_paid:+r.cpu_s/+r.paid_on_time,
        paid_per_elapsed_second:+r.paid_on_time/+r.elapsed_s,
        highest:records(steps).filter(s=>s.run===r.run&&["pay2","job2"].includes(s.cohort))
            .map(s=>({cohort:s.cohort,scheduled:+s.scheduled,inside:+s.inside,on_time:+s.on_time}))
    }))
    const p=JSON.parse(phase), groups=["l1b","l1c"].flatMap(r=>["job05","job1"].map(k=>p[r][k]))
    const pairs=groups.flatMap(g=>g.by_offer_pair)
    if (pairs.length!==18 || !pairs.every(t=>t.checkpoint_difference===32&&t.due_delta_s===60))
        throw Error("W3 phase drift")
    return {score_eligible:false,arms,paired_offsets:pairs.length,
        largest_inclusion_shift_s:Math.max(...groups.map(g=>Math.abs(g.half_delta_last_inclusion_observed_s))),
        final_shifts_s:groups.map(g=>g.half_delta_final_s)}
}
const input=Object.entries(pins).map(([file,sha])=>{
    const body=readFileSync(require('node:path').join(process.argv[2],file))
    if (createHash("sha256").update(body).digest("hex")!==sha) throw Error(file)
    return body.toString("utf8")
})
console.log(JSON.stringify(audit(...input),null,2))
