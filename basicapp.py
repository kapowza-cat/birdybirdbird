import logging
import britekit as bk
import hawkears as he

print(f"HawkEars version={he.__version__}")
cfg = he.get_config()
cfg.infer.max_models = 3

get_input = input("Enter filepath: ")

bk.util.set_logging(level=logging.INFO, timestamp=False)
#Run the analysis
he.commands.analyze(
    input_path=get_input,
    output_path="output",
    quiet=False,
)