import pandas as pd, sys
for f in sys.argv[1:]:
    df = pd.read_csv(f, nrows=2, dtype=str)
    print("###", f, len(df.columns))
    print(list(df.columns))
    print({k:(str(v)[:40]) for k,v in df.iloc[0].items()})
