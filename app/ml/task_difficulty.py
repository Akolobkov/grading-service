import random
def params_to_eval(params):
    return 0.4 * (params['ntypes']-1)/14 + 0.3 * (params['size']-7)/73 +0.2 * params['weather']  +0.1 * (params['temp'] in ['low', 'high'])
def eval_to_params(eval):
    eval = min(1, eval)
    sum = 0.4/15 + 0.3*7/80
    ans =  {
        'ntypes': 1,
        'size': 7,
        'weather': False,
        'temp': 'mid'
    }
    params = list(ans.keys())
    while sum  < eval - 0.00001:
        param = random.choice(params)
        if param == 'weather':
            ans[param] = True
            params.remove(param)
            sum += 0.2
        elif param  == 'temp':
            ans[param] = random.choice(['low','high'])
            params.remove(param)
            sum += 0.1
        elif param == 'ntypes' and ans[param] <15:
            ans[param] += 1
            sum  += (0.4/15)
        elif param == 'size' and ans[param] < 80:
            ans[param] += 1
            sum += (0.3)/80
    return ans

def params_to_eval_dict(params: dict) -> float:
    """
    Обёртка над params_to_eval для pydantic-модели (model_dump()).
    Принимает dict с ключами ntypes/size/weather/temp.
    """
    return params_to_eval(params)