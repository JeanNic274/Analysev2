import os
import sys

def temp_msg(msg):
    sys.stdout.write(f'\r\033[K{msg}')
    sys.stdout.flush()
import numpy as np
from numpy.lib import recfunctions as rfn
# Lazy imports
# from lmfit import Model, Parameters, models

from Python.app.Processing.misc import header_extract

col_names = {
    # 'Unknown' :                 [str(i) for i in range(20)],
    'spectre w/o bg' :          ['pixel','nm','count_cor_raw'],
    'spectre w/ bg' :           ['pixel','nm','count_raw','countbg','count_cor_raw'],
    'map APD MH' :              ["x","detx","y","dety","count1_raw","count2_raw","count_raw"],
    'map APD DAQ' :             ["x","detx","y","dety","count1_raw","count2_raw","count_raw"],
    'plmap' :                   ["x","y","detx","dety","count1_raw","count2_raw","count_raw"],
    'focus scan MH' :           ["f","detf","count_1","count_2","count_raw"], #todo
    'focus scan DAQ' :          ["f","detf","count_1","count_2","count_raw"],
    'trpl APD MH' :             ["ns","count1","count2"],
    'map spectre' :             ["x","detx","y","dety","max_count_raw","max_wl","count"],
    'polarisation spectre' :    ["deg","detdeg","idx","max_count_raw","max_wl","count"], #todo?
    'polarisation APD' :        ["deg","detdeg","count1","count2","count_raw"],
    'spectre c2n' :             ["ev","count_cor"],
}
col_merged = {
    'spectre w/o bg':          ['count_cor_raw'],
    'spectre w/ bg' :          ['count_cor_raw','count_raw'],
}

class Data_Set_Import:        
    def __init__(self,file_path=0,attrs=None,dataset=None,name=None):
        self.number = ""
        if file_path:
            self.name=os.path.basename(file_path)[:-4]
        else:
            self.name=name
            
        # if self.name.startswith('Data_'):
        #     self.name=self.name#[5:]
            
        if self.name.startswith('300gr-325nm_0-1pourcent_x74_10sx1_'):
            self.name=self.name[34:]
            
        if self.name.startswith('plmap_data_'):
            self.name=self.name[10:20]
            
        if file_path:
            self.attrs=header_extract(file_path)
        elif attrs:
            self.attrs=attrs
            self.data=dataset
        else:
            print('Missing either filepath or attrs')
            raise Exception('Missing either filepath or attrs')
        
        for k, v in self.attrs.items():
            setattr(self, k, v)
        if file_path:
            self.import_data(file_path)
        if self.file_type=='Unknown':
                print("Unknown Data File Type for "+self.name)
        self.init_data()
        self.data_transform = {'normalization_factor':1,'x_shift':0,'y_shift':0}
        
    def import_data(self,file_path):
    
        if self.file_type == "Empty file":
            self.data = np.zeros(10)
            raise Exception(f'{self.file_type} dataset')
        names = col_names.get(self.file_type)
        col_error = False
        if names is not None:
            data=np.genfromtxt(file_path,comments="#",delimiter="\t",encoding="latin-1")#,names=col_names[self.file_type]
            n_col = data.shape[1]
            if n_col <= len(names):
                
                structured = np.empty(
                    data.shape[0],
                    dtype=[(name, "f8") for name in names]
                )

                for i, name in enumerate(names):
                    if i < n_col:
                        structured[name] = data[:, i]
                    else: 
                        if "count_raw" in structured.dtype.names:
                            structured = rfn.drop_fields(structured, 'count_raw')
                            
                self.data = structured
            else: 
                col_error = True
                self.measure_type = 'Unknown'
                
        if names is None or col_error:
            print('Unknown data type/error in columns names, trying to get column names from file')
            with open(file_path, "r") as data:
                while True:
                    line = data.readline()
                    if not line.startswith('#') and line.strip(): break
                    line_header = line
                header = [e for e in line_header.strip().split('\t') if e]

                self.data = np.genfromtxt(data, names=header, comments="#",encoding="latin-1")
            # self.data=np.genfromtxt(file_path,comments="#",delimiter="\t",encoding="latin-1",names=True)
        self.data = np.nan_to_num(self.data, nan=0)
        
    def init_data(self):
        if self.file_type == "Empty file":
            return
        new_names = []
        new_values = []
        if 'ev' in self.data.dtype.names:
            new_names.append('nm')
            new_values.append(1239.8/self.data['ev'])
        if 'nm' in self.data.dtype.names:
            new_names.append('ev')
            new_values.append(1239.8/self.data['nm'])
        if 'count_raw' in self.data.dtype.names:
            new_names.append('count')
            new_values.append(self.data['count_raw'] / self.int_time)

        if 'count_cor_raw' in self.data.dtype.names:
            new_names.append('count_cor')
            new_values.append(self.data['count_cor_raw'] / self.int_time)
            
        if 'count1' in self.data.dtype.names:
            if 'count_raw' not in self.data.dtype.names:
                new_names.append('count')
                new_values.append((self.data['count1']+self.data['count2'])/self.int_time)
        if 'count1_raw' in self.data.dtype.names:
            if 'count_raw' not in self.data.dtype.names:
                new_names.append('count_raw')
                new_values.append((self.data['count1_raw']+self.data['count2_raw']))
                new_names.append('count')
                new_values.append((self.data['count1_raw']+self.data['count2_raw'])/self.int_time)

        if new_names:
            self.data = rfn.append_fields(
                self.data,
                new_names,
                new_values,
                usemask=False
            ) 
            
    def fit(self,graph,fit_idx):
        self.data_fit={'xfit':0,'yfit':0,'yfit_init':0}
        self.fit_result=fit_data(self,graph,fit_idx)
        self.fitted = True
 
    def __str__(self):
        return self.name
    def __repr__(self):
        return self.name
    
    
    
        
            





def fit_data(df,graph,fit_idx):
    lmfit_imported = sys.modules.get('lmfit',False)
    if not lmfit_imported:
        print('Getting lmfit, this may take several seconds',end='\r')
    from lmfit import Model, Parameters, models
    if not lmfit_imported:
        print("                                                                   ")
    
    parameters = graph.fit_params
    xaxis=graph.xaxis
    yaxis=graph.yaxis
    mask = ((df.data[xaxis] >= parameters['p0s'][fit_idx][0]) & (df.data[xaxis] <= parameters['p0s'][fit_idx][1]))
    yfit=df.data[yaxis][mask]
    xfit=df.data[xaxis][mask]
    
    p0=parameters['p0s'][fit_idx][2:]
    xfit0=0
    p0 = [x for x in p0 if x is not None]


    if parameters['model']=='Gaussian':
        nb_func=len(p0)//3
        cstmodel=len(p0)%3
        s=['a{}_'.format(i) for i in range(1, nb_func)]
        model=models.GaussianModel(prefix="a0_")
        model_type=models.GaussianModel()
        pars=Parameters()
        pars.add_many(
            ('a0_amplitude',p0[0],True,0,None),
            ('a0_center',p0[1],True,1,None),
            ('a0_sigma',p0[2],True,0,None),
            )
        for p_idx,pref in enumerate(s):
            model+=models.GaussianModel(prefix=pref)

            pars.add_many(
                (pref+"amplitude",p0[3*p_idx+3],True,0,None),
                (pref+'center',p0[3*p_idx+4],True,1,None),
                (pref+'sigma',p0[3*p_idx+5],True,0,None),
                )
    
    if parameters['model']=='Cauchy':
        nb_func=len(p0)//3
        cstmodel=len(p0)%3
        s=['a{}_'.format(i) for i in range(1, nb_func)]
        model=models.LorentzianModel(prefix="a0_")
        model_type=models.LorentzianModel()
        pars=Parameters()
        pars.add_many(
            ('a0_amplitude',p0[0],True,0,None),
            ('a0_center',p0[1],True,1,None),
            ('a0_sigma',p0[2],True,0,None),
            )
        for p_idx,pref in enumerate(s):
            model+=models.LorentzianModel(prefix=pref)

            pars.add_many(
                (pref+"amplitude",p0[3*p_idx+3],True,0,None),
                (pref+'center',p0[3*p_idx+4],True,1,None),
                (pref+'sigma',p0[3*p_idx+5],True,0,None),
                )
            
    if parameters['model']=='PseudoVoigt':
        nb_func=len(p0)//4
        cstmodel=len(p0)%4
        s=['a{}_'.format(i) for i in range(1, nb_func)]
        model=models.PseudoVoigtModel(prefix="a0_")
        model_type=models.PseudoVoigtModel()
        pars=Parameters()
        pars.add_many(
            ('a0_amplitude',p0[0],True,0,None),
            ('a0_center',p0[1],True,1,None),
            ('a0_sigma',p0[2],True,0,None),
            ('a0_fraction',p0[3],True,0,1),
            )
        for p_idx,pref in enumerate(s):
            model+=models.PseudoVoigtModel(prefix=pref)

            pars.add_many(
                (pref+"amplitude",p0[4*p_idx+4],True,0,None),
                (pref+'center',p0[4*p_idx+5],True,1,None),
                (pref+'sigma',p0[4*p_idx+6],True,0,None),
                (pref+'fraction',p0[4*p_idx+7],True,0,1),
                )
        
    if parameters['model']=='Exponential':
        
        xfit-=parameters['p0s'][fit_idx][0]
        xfit0=1
        
        nb_func=len(p0)//2
        cstmodel=len(p0)%2
        s=['a{}_'.format(i) for i in range(1, nb_func)]
        model=models.ExponentialModel(prefix="a0_")
        model_type=models.ExponentialModel()
        pars=Parameters()
        pars.add_many(
            ('a0_amplitude',p0[0],True,0,None),
            ('a0_decay',p0[1],True,0,None),
            )
        for p_idx,pref in enumerate(s):
            model+=models.ExponentialModel(prefix=pref)

            pars.add_many(
                (pref+"amplitude",p0[2*p_idx+2],True,0,None),
                (pref+'decay',p0[2*p_idx+3],True,0,None),
                )
    
    if parameters['model']=='StretchedExp':
        
        xfit-=parameters['p0s'][fit_idx][0]
        xfit0=1
        
        def StretchedExpModel(x,amplitude,decay,beta):
            return amplitude*((np.exp(-x/decay))**beta)
        cstmodel=len(p0)%3
        model=Model(StretchedExpModel)
        model_type=models.ExponentialModel()
        pars=Parameters()
        pars.add_many(
            ('amplitude',p0[0],True,0,None),
            ('decay',p0[1],True,0,None),
            ('beta',p0[2],True,0,1),
            )
        
    if cstmodel==1:
        model+=models.ConstantModel()
        pars.add('c',p0[-1],True,0,None)
    elif cstmodel ==2:
        model+=models.LinearModel()
        pars.add_many(
            ('slope',p0[-1],True,0,None),
            ('intercept',p0[-2],True,None,None)
        )
        
    if df.measure_type == 'trpl':
        result = model.fit(yfit, pars, x=xfit,weights=1/np.sqrt(np.abs(yfit)))
    else:
        result = model.fit(yfit, pars, x=xfit)#,weights=np.abs(yfit))

    if xfit0:
        xfit+=parameters['p0s'][fit_idx][0]

    
    if graph.fit_params['Print']:
        print(result.fit_report(show_correl=0))
    df.data_fit['xfit']=xfit
    
    df.data_fit['yfit']=result.best_fit
    if graph.fit_params['P_init']:
        df.data_fit['yfit']=np.column_stack(( df.data_fit['yfit'],result.init_fit))
    if graph.fit_params['Single']:
        comps = result.eval_components()
        df.data_fit['yfit']=np.column_stack(( df.data_fit['yfit'],comps['a0_']))
        for pref in s:
            df.data_fit['yfit']=np.column_stack(( df.data_fit['yfit'],comps[pref]))
    else:
        df.data_fit['yfit']=np.column_stack(( df.data_fit['yfit'],))
        
    print('----------------',df.measure_type,f'#{df.number} ',df.name, 'fit done -----------------')
    return result.params.valuesdict()











