# coding: utf-8
"""
/***************************************************************************
#Arquivo: variogram_models.py

                                 A QGIS plugin

                              -------------------
        begin                : 2018-08-15
        git sha              : $Format:%H$
        copyright            : (C) 2018 by Gustavo Willam Pereira
                                           Domingos Sárvio Magalhães Valente 
                                           Daniel Marçal de Queiroz
                                           Andre Luiz de Freitas Coelho
                                           Sandro Manuel Carmelino Hurtado
        email                : gustavowillam@gmail.com
 ***************************************************************************/
"""

import numpy as np

def linear_variogram_model(d, nugget, range_, psill):
    """Linear model"""
    slope = (psill - nugget) / range_
    return slope * d + nugget

def linear_sill_variogram_model(d, nugget, range_, psill):
    """Linear with sill model"""
    slope = (psill - nugget) / range_
    return np.where(d <= range_, slope * d + nugget, psill)

def hole_effect_variogram_model(d, nugget, range_, psill):
    """Hole Effect model"""
    return np.full(len(d), (psill + nugget) / 2)

def spherical_variogram_model(d, nugget, range_, psill):
    """Spherical semivariogram model"""
    return np.where(
        d < range_,
        nugget + (psill - nugget) * (1.5 * d / range_ - 0.5 * d ** 3 / range_ ** 3),
        psill
    )

def exponential_variogram_model(d, nugget, range_, psill):
    """Exponential semivariogram model"""
    return nugget + (psill - nugget) * (1 - np.exp(-3.0 * d / range_))

def gaussian_variogram_model(d, nugget, range_, psill):
    """Gaussian semivariogram model"""
    return nugget + (psill - nugget) * (1 - np.exp(-3.0 * d ** 2 / (range_ ** 2)))

def build_variogram(model_type, nugget, range_, psill):
    """Seleciona o modelo de semivariograma com base no tipo"""
    models = {
        "linear": linear_variogram_model,
        "linear-sill": linear_sill_variogram_model,
        "spherical": spherical_variogram_model,
        "gaussian": gaussian_variogram_model,
        "exponential": exponential_variogram_model,
        "hole-effect": hole_effect_variogram_model
    }

    if model_type not in models:
        raise ValueError(f"Modelo de semivariograma inválido: {model_type}")

    return lambda h: models[model_type](h, nugget, range_, psill)
