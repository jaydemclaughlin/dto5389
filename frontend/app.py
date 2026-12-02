import streamlit as st
st.set_page_config(
page_title="Hospital Supplies Inventory Management System",
page_icon="+",
layout="wide"
)
st.title("Hospital Supplies Inventory Management System")
st.subheader("Inventory Dashboar")
st.write("Welcome to the hospital supply automation system.")
st.divider() 
col1, col2, col3, col4 = st.columns (4)
col1.metric("Total Supply Types", 150)
col2.metric("Low-Stock Items", 12)
col3.metric("ExpirationAlerts", 5)
col4.metric("Inventory Value", "$25,000")
