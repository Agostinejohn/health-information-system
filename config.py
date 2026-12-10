import os
from dotenv import load_dotenv

load_dotenv()


def _get_db_url():
    url = os.getenv('DATABASE_URL', 'sqlite:///health.db')
    if url.startswith('postgres://'):
        url = url.replace('postgres://', 'postgresql+psycopg2://', 1)
    elif url.startswith('postgresql://'):
        url = url.replace('postgresql://', 'postgresql+psycopg2://', 1)
    return url


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-change-in-prod')
    SQLALCHEMY_DATABASE_URI = _get_db_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
    }
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'jwt-secret-change-in-prod')
    JWT_ACCESS_TOKEN_EXPIRES = 3600

    # Paystack (https://paystack.com/docs). Billing checkout is disabled until
    # PAYSTACK_SECRET_KEY is set. Use sk_test_... keys outside production.
    PAYSTACK_SECRET_KEY = os.getenv('PAYSTACK_SECRET_KEY')
    PAYSTACK_CALLBACK_URL = os.getenv('PAYSTACK_CALLBACK_URL')
    # Only for local testing with scripts/paystack_simulator.py; production
    # refuses to start unless this is the real Paystack API.
    PAYSTACK_API_BASE = os.getenv('PAYSTACK_API_BASE', 'https://api.paystack.co')
    PAYSTACK_CURRENCIES = {
        code.strip().upper() for code in os.getenv('PAYSTACK_CURRENCIES', 'KES').split(',') if code.strip()
    }
    BILLING_PERIOD_DAYS = int(os.getenv('BILLING_PERIOD_DAYS', '30'))
    BILLING_GRACE_DAYS = int(os.getenv('BILLING_GRACE_DAYS', '3'))


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    WEBHOOK_REQUIRE_HTTPS = True
    def validate(self):
        insecure_values = {
            'SECRET_KEY': ('dev-secret-change-in-prod',),
            'JWT_SECRET_KEY': ('jwt-secret-change-in-prod',),
        }
        missing = []
        for setting, defaults in insecure_values.items():
            value = getattr(self, setting, '')
            if not value or value in defaults or len(value) < 32:
                missing.append(setting)

        if getattr(self, 'PAYSTACK_API_BASE', '') != 'https://api.paystack.co':
            missing.append('PAYSTACK_API_BASE')

        database_url = getattr(self, 'SQLALCHEMY_DATABASE_URI', '')
        if database_url.startswith('sqlite:'):
            missing.append('DATABASE_URL')

        if missing:
            raise RuntimeError(
                'Production configuration is incomplete or insecure: '
                + ', '.join(sorted(set(missing)))
            )


config_map = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': DevelopmentConfig,
}


def get_config():
    env = os.getenv('FLASK_ENV', 'development')
    return config_map.get(env, DevelopmentConfig)