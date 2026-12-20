import sys
import re
def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()

temp_msg('importing numpy')
import numpy as np
# temp_msg('importing scipy')
# from scipy.interpolate import interp1d


def normalize_lines(lines, lines_fit, datasets, xlim=None, xaxis='nm', yaxis='count', toggle=1):
    
    if xlim is None:
        xlim = [-np.inf, np.inf]

    for filepath, line in lines.items():
        data = datasets[filepath].data
        y = data[yaxis]

        mask = (data[xaxis] >= xlim[0]) & (data[xaxis] <= xlim[1])
        y_cut = y[mask]

        factor = 1.0
        enabled = bool(toggle)

        if enabled and y_cut.size:
            candidate = y_cut.max()
            if candidate != 0:
                factor = float(candidate)

        transform = datasets[filepath].data_transform
        transform['normalization_factor'] = factor
        transform['normalization_enabled'] = enabled and factor != 1.0

        line.set_ydata(y / factor)

        fit_lines = lines_fit.get(filepath)
        if fit_lines:
            y_fit = datasets[filepath].data_fit.get('yfit')

            for fit_index, fit_line in enumerate(fit_lines):
                if y_fit is None:
                    continue

                if getattr(y_fit, 'ndim', 1) > 1:
                    fit_ydata = y_fit[:, fit_index]
                else:
                    fit_ydata = y_fit

                fit_line.set_ydata(fit_ydata / factor)
            
def offset_lines(GraphClass, yoffset=0, xaxis='nm',
                 yaxis='count', filepath=False):
    def apply_offsets(path, line):
        data = GraphClass.datasets[path].data
        y = data[yaxis]
        x = data[xaxis]

        transform = GraphClass.datasets[path].data_transform
        factor = 1.0

        if transform.get('normalization_enabled', False):
            factor = transform.get('normalization_factor', 1.0)

        offset = (
            float(GraphClass.main.datasets[path].number) - 1
        ) * np.float64(yoffset)

        xoffset = GraphClass.toggles['xoffsets'].get(path, 0)

        line.set_ydata(y / factor + offset)
        line.set_xdata(x + np.float64(xoffset))

    if filepath:
        if filepath not in GraphClass.lines:
            return

        apply_offsets(filepath, GraphClass.lines[filepath])

        fit_lines = GraphClass.lines_fit.get(filepath)
        if not fit_lines:
            return

        transform = GraphClass.datasets[filepath].data_transform
        factor = (
            transform.get('normalization_factor', 1.0)
            if transform.get('normalization_enabled', False)
            else 1.0
        )
        offset = (
            float(GraphClass.main.datasets[filepath].number) - 1
        ) * np.float64(yoffset)

        xoffset = GraphClass.toggles['xoffsets'].get(filepath, 0)
        y_fit = GraphClass.datasets[filepath].data_fit['yfit']
        x_fit = GraphClass.datasets[filepath].data_fit['xfit']

        for fit_index, fit_line in enumerate(fit_lines):
            if getattr(y_fit, 'ndim', 1) > 1:
                fit_ydata = y_fit[:, fit_index]
            else:
                fit_ydata = y_fit

            fit_line.set_ydata(fit_ydata / factor + offset)
            fit_line.set_xdata(x_fit + np.float64(xoffset))
        return

    for path, line in GraphClass.lines.items():
        apply_offsets(path, line)

        fit_lines = GraphClass.lines_fit.get(path)
        if not fit_lines:
            continue

        transform = GraphClass.datasets[path].data_transform
        factor = (
            transform.get('normalization_factor', 1.0)
            if transform.get('normalization_enabled', False)
            else 1.0
        )
        offset = (
            float(GraphClass.main.datasets[path].number) - 1
        ) * np.float64(yoffset)

        xoffset = GraphClass.toggles['xoffsets'].get(path, 0)
        y_fit = GraphClass.datasets[path].data_fit['yfit']
        x_fit = GraphClass.datasets[path].data_fit['xfit']

        for fit_index, fit_line in enumerate(fit_lines):
            if getattr(y_fit, 'ndim', 1) > 1:
                fit_ydata = y_fit[:, fit_index]
            else:
                fit_ydata = y_fit

            fit_line.set_ydata(fit_ydata / factor + offset)
            fit_line.set_xdata(x_fit + np.float64(xoffset))
            
def evnm_swap(lines):
    for filepath, line in lines.items():
        if type(line) == list:
            for lin in line:
                lin.set_xdata(1239.8/lin.get_xdata())  
        else:        
            line.set_xdata(1239.8/line.get_xdata())          
            
def fetch_label(data,labels='',toggles={}):
    labels=data.text+labels
    if toggles == {}:
        return data.text[:-2]
    _check_if=0
    for (k,v) in toggles.items():
        if v:
            labels+=k+', '
            _check_if=1
    if _check_if:
        labels=labels[:-2]
    if labels=="":
        return data.name
    labels = re.split(', ', labels)
    label=""
    for lab in labels:
        label+=str(getattr(data,lab,lab))+", "
    return label[:-2]

def set_fig_title(fig,title,df):
    if "," in title:
        titlec=title.split(', ')
        title=getattr(df,titlec[0],titlec[0])
        for attribut in titlec[1:]:
            title+=', '+getattr(df,attribut,attribut)
    else:
        title=getattr(df,title,title)
    fig.suptitle(title)
            
def set_ax_lim(ax,lim,x=False,y=False):
    if type(lim)==str:
        limits=[i for i in lim.split(',')]
    elif type(lim)==tuple:
        limits=lim
    if len(limits)==2:
        if limits[0]:
            lim=[float(limits[0]),float(limits[1])]
        else:
            lim=[None,float(limits[1])]
    else:
        lim=[float(limits[0]),None]
    if x:
        ax.set_xlim(lim)
    if y:
        ax.set_ylim(lim)
            
def merge_spectra(dfs,axis=('count', 'count_cor'),x_axis='nm',step=0.05):
    dfs = list(dfs)
    from scipy.interpolate import interp1d
    if not dfs:
        return None

    min_wl = min(df.data[x_axis].min() for df in dfs)
    max_wl = max(df.data[x_axis].max() for df in dfs)

    target_wavelengths = np.arange(min_wl,max_wl,step)

    spectra = []
    spectra_cor = []

    for df in dfs:

        x = df.data[x_axis]
        y = df.data[axis[0]]

        f = interp1d(x,y,kind='slinear',bounds_error=False,fill_value=np.nan)

        spectra.append(f(target_wavelengths))

        if len(axis) > 1:

            y_cor = df.data[axis[1]]
            f_cor = interp1d(x,y_cor,kind='slinear',bounds_error=False,fill_value=np.nan)

            spectra_cor.append(f_cor(target_wavelengths))

    spectra = np.array(spectra)

    merged = np.nanmean(spectra,axis=0)

    if len(axis) > 1:

        spectra_cor = np.array(spectra_cor)
        merged_cor = np.nanmean(spectra_cor,axis=0)

        result = np.empty(
            len(target_wavelengths),
            dtype=[
                (x_axis, 'f8'),
                (axis[0], 'f8'),
                (axis[1], 'f8')
            ])

        result[x_axis] = target_wavelengths
        result[axis[0]] = merged
        result[axis[1]] = merged_cor

    else:

        result = np.empty(
            len(target_wavelengths),
            dtype=[
                (x_axis, 'f8'),
                (axis[0], 'f8')
            ])

        result[x_axis] = target_wavelengths
        result[axis[0]] = merged

    return result




