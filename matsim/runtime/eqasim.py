import os, os.path, shutil

import matsim.runtime.git as git
import matsim.runtime.java as java
import matsim.runtime.maven as maven

DEFAULT_EQASIM_VERSION = "2.0.0"
# DEFAULT_EQASIM_BRANCH = "localChanges"
# # DEFAULT_EQASIM_COMMIT = "1995b11"
# DEFAULT_EQASIM_COMMIT = "328a119"
# # DEFAULT_EQASIM_REPOSITORY = "https://github.com/eqasim-org/eqasim-java.git"
# # DEFAULT_EQASIM_VERSION = "2.1.0"
# # DEFAULT_EQASIM_BRANCH = "change_modalPreferences"
# # DEFAULT_EQASIM_COMMIT = "2d86c23"
# DEFAULT_EQASIM_REPOSITORY = "https://github.com/Fujuro/eqasim-java.git"
DEFAULT_EQASIM_BRANCH = "nonexistantBranch"
DEFAULT_EQASIM_COMMIT = "abc123"
DEFAULT_EQASIM_REPOSITORY = "https://github.com/Fujuro/eqasim-java.git"

def configure(context):
    git.configure(context)
    java.configure(context)
    maven.configure(context)

    context.config("eqasim_version", DEFAULT_EQASIM_VERSION)
    context.config("eqasim_branch", DEFAULT_EQASIM_BRANCH)
    context.config("eqasim_commit", DEFAULT_EQASIM_COMMIT)
    context.config("eqasim_repository", DEFAULT_EQASIM_REPOSITORY)
    context.config("eqasim_path", "")
    context.config("eqasim_local_source", "")

def run(context, command, arguments, cwd = None):
    # Make sure there is a dependency
    jar_path = context.stage("matsim.runtime.eqasim")
    jar_path = "{}/{}".format(context.path("matsim.runtime.eqasim"), jar_path)
    java.run(context, command, arguments, jar_path, cwd=cwd)

def execute(context):
    version = context.config("eqasim_version")
    local_source = context.config("eqasim_local_source")
    jar_path_prebuilt = context.config("eqasim_path")

    if jar_path_prebuilt != "":
        # Case 1: use a prebuilt JAR directly
        os.makedirs("%s/eqasim-java/ile_de_france/target" % context.path())
        shutil.copy(jar_path_prebuilt,
            "%s/eqasim-java/ile_de_france/target/ile_de_france-%s.jar" % (context.path(), version))
        
    elif local_source != "":
        # Case 2: build from a local source folder, no git involved
        print("Building eqasim-java from local source: %s" % local_source)
        maven.run(context, [
            "-Pstandalone", "--projects", "ile_de_france", "--also-make",
            "package", "-DskipTests=true"
        ], cwd=local_source)

        built_jar = "%s/ile_de_france/target/ile_de_france-%s.jar" % (local_source, version)
        if not os.path.exists(built_jar):
            raise RuntimeError("JAR was not created. Wrong eqasim_version specified?")

        # Copy into the cache so the pipeline can find it in the expected place
        os.makedirs("%s/eqasim-java/ile_de_france/target" % context.path(), exist_ok=True)
        shutil.copy(built_jar,
            "%s/eqasim-java/ile_de_france/target/ile_de_france-%s.jar" % (context.path(), version))
        
    else:
        # Case 3: clone from git and build
        branch = context.config("eqasim_branch")
        git.run(context, [
            "clone", "--single-branch", "-b", branch,
            context.config("eqasim_repository"), "eqasim-java"
        ])

        commit = context.config("eqasim_commit")
        git.run(context, [
            "checkout", commit
        ], cwd="%s/eqasim-java" % context.path())

        maven.run(context, [
            "-Pstandalone", "--projects", "ile_de_france", "--also-make",
            "package", "-DskipTests=true"
        ], cwd="%s/eqasim-java" % context.path())

        if not os.path.exists("%s/eqasim-java/ile_de_france/target/ile_de_france-%s.jar" % (context.path(), version)):
            raise RuntimeError("The JAR was not created correctly. Wrong eqasim_version specified?")

    return "eqasim-java/ile_de_france/target/ile_de_france-%s.jar" % version

def validate(context):
    git.validate(context)
    java.validate(context)
    maven.validate(context)

    # Case 1: prebuilt JAR
    path = context.config("eqasim_path")
    if path != "":
        if not os.path.exists(path):
            raise RuntimeError("Cannot find eqasim JAR at: %s" % path)
        return os.path.getmtime(path)

    # Case 2: local source folder
    local_source = context.config("eqasim_local_source")
    if local_source != "":
        if not os.path.exists(local_source):
            raise RuntimeError("Cannot find local eqasim source at: %s" % local_source)
        # Walk the source tree so any file change triggers a rebuild
        latest_mtime = 0
        for root, dirs, files in os.walk(local_source):
            # skip the target folder — those are build artifacts, not source changes
            dirs[:] = [d for d in dirs if d != "target"]
            for f in files:
                if f.endswith(".java") or f.endswith(".xml"):
                    mtime = os.path.getmtime(os.path.join(root, f))
                    latest_mtime = max(latest_mtime, mtime)
        return latest_mtime

    # Case 3: git — no extra validation needed
    return True
