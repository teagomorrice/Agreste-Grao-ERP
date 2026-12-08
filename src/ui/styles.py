import streamlit as st

def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1280px;
        }

        .login-hero {
            background: linear-gradient(135deg, #3B261A 0%, #6F4E37 60%, #8C6246 100%);
            color: #FAF7F2;
            padding: 2.2rem 2.5rem;
            border-radius: 16px;
            margin-bottom: 1.8rem;
            box-shadow: 0 10px 28px rgba(44, 30, 22, 0.14);
        }
        .login-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.16);
            padding: 0.25rem 0.75rem;
            border-radius: 999px;
            font-size: 0.78rem;
            letter-spacing: 0.04em;
            font-weight: 600;
            margin-bottom: 0.75rem;
        }
        .login-hero h1 {
            margin: 0 0 0.25rem 0;
            color: #FFFFFF;
            font-size: 2.1rem;
        }
        .login-subtitle {
            margin: 0 0 0.75rem 0;
            color: #F3DFC8;
            font-size: 1.05rem;
            font-weight: 500;
        }
        .login-desc {
            margin: 0;
            color: #EFE8DF;
            font-size: 0.94rem;
            max-width: 780px;
            line-height: 1.5;
        }

        .module-header {
            background: #FFFFFF;
            border: 1px solid #E5DDD3;
            border-left: 5px solid #6F4E37;
            border-radius: 12px;
            padding: 1.1rem 1.4rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 2px 8px rgba(44, 30, 22, 0.04);
        }
        .module-header h2 {
            margin: 0 0 0.2rem 0;
            font-size: 1.45rem;
            color: #2C1E16;
        }
        .module-header p {
            margin: 0;
            color: #6B5B50;
            font-size: 0.92rem;
        }

        .sidebar-brand {
            padding: 0.5rem 0 0.8rem 0;
            border-bottom: 1px solid #DDD2C5;
            margin-bottom: 0.85rem;
        }
        .sidebar-brand h3 {
            margin: 0;
            color: #3B261A;
            font-size: 1.2rem;
        }
        .sidebar-brand small {
            color: #7A6759;
            font-size: 0.78rem;
        }
        .user-card {
            background: #FFFFFF;
            border: 1px solid #E2D7CA;
            border-radius: 10px;
            padding: 0.75rem 0.9rem;
            margin-bottom: 0.85rem;
            font-size: 0.84rem;
        }
        .user-card .user-name {
            font-weight: 600;
            color: #2C1E16;
            margin-bottom: 0.1rem;
        }
        .user-card .user-email {
            color: #6B5B50;
            font-size: 0.78rem;
            word-break: break-all;
        }
        .user-card .user-role {
            display: inline-block;
            margin-top: 0.4rem;
            background: #EFE4D8;
            color: #5C3D28;
            padding: 0.12rem 0.5rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
        }

        .flow-card {
            background: #FFFFFF;
            border: 1px solid #E5DDD3;
            border-radius: 12px;
            padding: 1rem;
            height: 100%;
        }
        .flow-card h4 {
            margin: 0 0 0.35rem 0;
            color: #3B261A;
            font-size: 0.98rem;
        }
        .flow-card p {
            margin: 0;
            color: #635347;
            font-size: 0.84rem;
            line-height: 1.45;
        }

        [data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E5DDD3;
            border-radius: 12px;
            padding: 0.9rem 1.05rem;
            box-shadow: 0 1px 4px rgba(44, 30, 22, 0.03);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
