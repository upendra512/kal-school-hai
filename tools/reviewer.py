"""Create one new demo reviewer in the deployed Cognito pool without sending email."""

import argparse
import getpass

import boto3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--district", choices=["Budaun", "Kanpur Nagar"], required=True)
    parser.add_argument("--profile", required=True)
    args = parser.parse_args()
    region, sep, suffix = args.pool.partition("_")
    if not sep or not suffix:
        parser.error("Expected a regional Cognito user pool ID")
    session = boto3.Session(profile_name=args.profile, region_name=region)
    client = session.client("cognito-idp")
    account = session.client("sts").get_caller_identity()["Account"]
    print(f"Creating {args.username} for {args.district} in {account} / {args.pool}")
    password = getpass.getpass("New unique reviewer password (hidden) ")
    if not password or password != getpass.getpass("Confirm password (hidden) "):
        raise SystemExit("Missing or mismatched password")
    user = {"UserPoolId": args.pool, "Username": args.username}
    client.admin_create_user(
        **user,
        MessageAction="SUPPRESS",
        UserAttributes=[
            {"Name": "custom:district", "Value": args.district},
            {"Name": "custom:reviewer", "Value": "yes"},
        ],
    )
    client.admin_set_user_password(**user, Password=password, Permanent=True)
    print("Reviewer created. Sign in from the staff page.")


if __name__ == "__main__":
    main()
