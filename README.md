## Getting started with a new training content repository

- Open the [course-starter-template](https://github.com/RedHatQuickCourses/course-starter-template)

- Click the `Use this template` button and select the `Create a new repository` option.

![use-this-template.png](./images/use-this-template.png)

- On the `Create a new repository` page, select the options as highlighted in the image below and then click the `Create repository` button at the bottom of the page.

![create-new-repo.png](./images/create-new-repo.png)

- Clone this repository on your local system:
```
git clone git@github.com:RedHatQuickCourses/my-training-repository.git
```
NOTE: Use your repository URL in the above command.

- Go into the course repository directory and initialize the course.
```
cd my-training-repository/
sh course-init.sh --type bfx --lab demo
```
NOTE: If you are using a Mac, use *zsh* in place of *sh* in the above command.

Sample output:
```
Initializing my-training-repository . . . done

Please replace the specified strings in the files below and commit the changes before proceeding with the course development.
antora.yml:title: REPLACE Course Title
```

- Edit the files prompted by the course initialization script.

- Commit the changes made by the course initialization script and your manual edits.
```
 git status
 git add -A; git commit -m "course initialization"
 git push origin main
```

- Browse your git repository URL

- On your GitHub repo page, in the left-hand side pane, click the settings gear icon near the `About` heading.

- Check the `Use your GitHub Pages website` option and then click the `Save changes` button.

![github-pages-setting](./images/github-pages-setting.png)

- You should now see the link to access the rendered content within that same block.

![quickcourse-rendered-url](./images/quickcourse-rendered-url.png)

FIXME: highlight the relevant area on images.

**SEE ALSO**

- [Development using devspace](./DEVSPACE.md)
- [Guideline for editing your content](./USAGEGUIDE.adoc)
