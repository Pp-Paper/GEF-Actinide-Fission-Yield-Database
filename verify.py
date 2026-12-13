"""Read-only checks of the distributed Task B GEF tables. Python 3.9+, standard library."""
import csv, gzip, hashlib, io, json, math, sys
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
base = Path(__file__).resolve().parent

def check(ok, where):
    if not ok:
        raise ValueError(str(where))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def rows(rel):
    with (base / rel).open(encoding="utf-8", newline="") as fp:
        yield from csv.DictReader(fp)

def read(rel):
    return json.loads((base / rel).read_text(encoding="utf-8"))

def main():
    files = list(rows("audit/SHA256SUMS.csv"))
    for item in files:
        f = base / item["file"]
        check(f.is_file() and f.stat().st_size == int(item["bytes"]) and
              sha(f.read_bytes()) == item["sha256"], item["file"])
    control = read("audit/validation.json")
    index = list(rows("run_index.csv"))
    masks = {r["target"]: r for r in rows("targets.csv")}
    expected = {(t, e) for t in masks for e in range(1, 41)}
    found = {(r["reaction"].split("(")[0], int(r["e_inc_mev"])) for r in index}
    check(len(masks) == 31 and found == expected and len(index) == len(found) == 1240, "grid")
    schema = read("schemas/tables.json")["tables"]
    for filename, key in [("run_index.csv", "run_index_v1"), ("seeds.csv", "seeds_v1"),
                          ("auxiliary/prefission_chances.csv", "prefission_chances_v1")]:
        names = [f["name"] for f in schema[key]["fields"]]
        required = [f["name"] for f in schema[key]["fields"] if not f["nullable"]]
        for r in rows(filename):
            check(list(r) == names and all(r[k] for k in required), (filename, r["run_id"]))
    seeds = {r["run_id"]: int(r["seed"]) for r in rows("seeds.csv")}
    check(len(seeds) == len(set(seeds.values())) == len(index), "seed count")
    lookup = {r["run_id"]: r for r in rows("audit/source_hashes.csv")}
    pairs = {r["run_id"]: int(r["actual_fission_pairs"]) for r in index}
    check(min(pairs.values()) >= 1_000_000 and sum(pairs.values()) == control["total_pairs"], "events")
    check(set(seeds) == set(lookup) == set(pairs), "run ids")
    channels, compressed = Counter(), Counter()
    neutrons = Counter()
    for row in rows("auxiliary/prefission_chances.csv"):
        rid = row["run_id"]
        n = pairs[rid]
        count = int(row["count"])
        p, s, t = (int(row[k]) for k in ("p_pre_saddle", "n_pre_saddle", "n_saddle_scission"))
        no = str(s + 1) if p == 0 else ""
        check(int(row["events"]) == n and count > 0 and float(row["fraction"]) == count/n, rid)
        check(row["neutron_only_chance"] == no and int(row["nu_pre_fission"]) == s+t, rid)
        check(row["source_sha256"] == lookup[rid]["pair_counts_sha256"], rid)
        channels[rid, no] += count
        neutrons[rid] += count * (s+t)
    totals = Counter()
    for row in rows("auxiliary/chance_fractions.csv"):
        rid, no = row["run_id"], row["neutron_only_chance"]
        n = pairs[rid]
        count = int(row["count"])
        check((row["channel"] == "charged") == (no == ""), rid)
        check(int(row["events"]) == n and count > 0 and float(row["fraction"]) == count/n, rid)
        compressed[rid, no] += count
        totals[rid] += count
    check(compressed == channels and dict(totals) == pairs, "chance partition")
    nb = {r["run_id"]: r for r in rows("auxiliary/neutron_balance.csv")}
    check(nb.keys() == pairs.keys(), "neutron grid")
    for rid, n in pairs.items():
        check(neutrons[rid]/n == float(nb[rid]["mean_nu_pre_fission"]), rid)
    files = {"post_ind": "main/gef.csv.gz", **{k: "auxiliary/"+k+"/gef.csv.gz"
             for k in ["pre_ind", "mass", "charge"]}}
    header = (",".join(k["name"] for k in schema["yield_long_v1"]["fields"]) + "\n").encode()
    digest = hashlib.sha256(header)
    nrows = Counter()
    depths = {"post_ind": [("ind", "post")], "pre_ind": [("ind", "pre")],
              "mass": [("mass", "post"), ("mass", "pre")],
              "charge": [("charge", "post"), ("charge", "pre")]}
    with ExitStack() as context:
        stream = {k: context.enter_context(gzip.open(base/f,"rb")) for k,f in files.items()}
        check(all(s.readline() == header for s in stream.values()), "table header")
        for r in index:
            rid = r["run_id"]
            info = read(r["record_file"])
            paths = info["files"]["tables"]
            check(info["run_id"] == rid and info["random_seeds"]["fixed_seed"] == seeds[rid], rid)
            check(info["statistics"]["actual_completed_fission_pairs"] == pairs[rid], rid)
            check(info["quality"]["training_approved"] is False, rid)
            check(sha((base / info["files"]["inputs"]).read_bytes()) == lookup[rid]["input_sha256"], rid)
            for k,s in stream.items():
                b = gzip.decompress((base / paths[k]).read_bytes())
                check(b.startswith(header) and b[len(header):] == s.read(len(b)-len(header)), (rid,k))
                if k == "post_ind":
                    check(sha(b) == r["yields_sha256"] == lookup[rid]["post_sha256"], rid)
                    digest.update(b[len(header):])
                nrows[k] += b.count(b"\n") - 1
                if "--full" not in sys.argv:
                    continue
                sums, keys = defaultdict(list), set()
                for v in csv.reader(io.StringIO(b[len(header):].decode("utf8"))):
                    check(len(v) == 15 and v[0:3] == ["gef",r["system"],r["reaction"]], rid)
                    check(v[3:5] == [r["e_inc_mev"],r["e_star_mev"]] and v[11:14] == ["per_fission",rid,"model"],rid)
                    ob,stage = v[7],v[8]
                    check((ob,stage) in depths[k] and (v[5] == "") == (ob == "mass")
                          and (v[6] == "") == (ob == "charge"), rid)
                    key = tuple(v[5:9])
                    check(key not in keys and 0 <= float(v[9]) <= 2, rid)
                    check(not v[10] or (math.isfinite(float(v[10])) and float(v[10]) >= 0), rid)
                    keys.add(key)
                    sums[ob,stage].append(float(v[9]))
                check(all(abs(math.fsum(sums[u])-2)<1e-12 for u in depths[k]), (rid,k))
        check(all(s.read(1)==b"" for s in stream.values()), "extra aggregate data")
    check(dict(nrows)==control["rows"] and digest.hexdigest()==control["main_uncompressed_sha256"], "row counts")
    print("OK", len(found), "runs,", sum(pairs.values()), "fission pairs,", dict(nrows))

if __name__ == "__main__":
    main()
