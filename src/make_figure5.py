"""Figure 5: final mode accepts M5-calculated age tables; provisional mode uses raw dates."""
from datetime import date
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def provisional_age(birth, award, year):
    """Year difference if day/month unavailable; exact completed years otherwise. M5 owns final policy."""
    try:
        by = int(str(birth)[:4]); ay = int(str(year))
        if by < 1 or ay < by:
            return None
        try:
            b, a = date.fromisoformat(birth), date.fromisoformat(award)
            if a.year != ay or a < b:
                return None
            return a.year-b.year-((a.month,a.day)<(b.month,b.day))
        except (ValueError, TypeError):
            return ay-by
    except (ValueError, TypeError):
        return None


def plot_age(before, after, output, provisional=False):
    """Inputs are DataFrames with age_at_award numeric; missing/invalid ages excluded and counted."""
    series=[]
    for table in (before,after):
        values=pd.to_numeric(table['age_at_award'],errors='coerce').dropna()
        series.append(values[values>0])
    fig, ax=plt.subplots(figsize=(9,5))
    both=pd.concat(series)
    if both.empty:
        raise ValueError('No valid ages to plot')
    bins=range(0,max(10,int(both.max())+10),5)
    for values,label,color in zip(series,['Before','After'],['#5B7893','#C46A45']):
        ax.hist(values,bins=bins,histtype='step',linewidth=2,label=f'{label} (n={len(values)})',color=color)
    ax.set(title='Age at award before and after cleaning'+(' — provisional (M5 pending)' if provisional else ''),xlabel='Age at award (years)',ylabel='Prize records (count)')
    ax.legend(); ax.grid(axis='y',alpha=.2); fig.tight_layout()
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,dpi=160); plt.close(fig)
    return len(series[0]),len(series[1])


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description='Final Figure 5 using M5-calculated ages')
    p.add_argument('before'); p.add_argument('after'); p.add_argument('output'); args=p.parse_args()
    print(plot_age(pd.read_csv(args.before),pd.read_csv(args.after),args.output))
