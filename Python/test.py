import pstats
profile = pstats.Stats("profile.prof")

profile.print_callers("get_layout")
profile.print_callers("get_text_width_height_descent")
profile.print_stats("refresh_curves|refresh_curve|_refresh|legend|tight_layout")