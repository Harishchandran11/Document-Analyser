import streamlit as st
import pandas as pd

def show_performance_charts(analysis_results):
    """
    analysis_results: list of dicts
    [
      {"topic": "Networking", "is_correct": True},
      ...
    ]
    """

    df = pd.DataFrame(analysis_results)

    if df.empty:
        st.warning("No data available for analytics")
        return

    # ------------------------
    # Overall Performance Pie
    # ------------------------
    correct = df["is_correct"].sum()
    wrong = len(df) - correct

    pie_data = pd.DataFrame({
        "Result": ["Correct", "Wrong"],
        "Count": [correct, wrong]
    })

    st.subheader("📊 Overall Performance")
    st.pyplot(
        pie_data.set_index("Result").plot.pie(
            y="Count",
            autopct="%1.1f%%",
            legend=False
        ).figure
    )

    # ------------------------
    # Topic-wise Bar Chart
    # ------------------------
    topic_score = df.groupby("topic")["is_correct"].mean() * 100

    st.subheader("📈 Topic-wise Accuracy (%)")
    st.bar_chart(topic_score)
