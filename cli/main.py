import os, sys, json, argparse, boto3


def run():
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("--email", default=os.environ.get("YT_EMAIL"))
    p.add_argument("--langs", default="en")
    p.add_argument("--state-machine-arn", default=os.environ.get("STATE_MACHINE_ARN"))
    args = p.parse_args()

    if not args.state_machine_arn:
        print("STATE_MACHINE_ARN not set. Export it or pass --state-machine-arn.", file=sys.stderr)
        sys.exit(1)

    sfn = boto3.client("stepfunctions", region_name=os.environ.get("AWS_REGION","us-east-1"))
    payload = {"url": args.url, "email": args.email, "langs": args.langs}
    resp = sfn.start_execution(stateMachineArn=args.state_machine_arn, input=json.dumps(payload))
    print(f"Started execution: {resp['executionArn']}")


