To run this on your device, these commands must be typed into the vscode terminal in order:

pip install virtualenv 
Remove-Item -Recurse -Force env -ErrorAction SilentlyContinue
python -m venv env
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
.\env\Scripts\activate
pip install -r requirements.txt

And within venv, use python app.py to run.

To reset env, do the steps again. They automatically delete and replace it.

To reset the website, delete the site.db file, the code will recreate it with a built in admin account.
I cleared the one used for the screenshots because I didn't want to include the random
 assortment of PDFs I used as CVs in the assignment. The blank database will include an
 admin account with a username of "admin01" and a password of "admin01", and by creating more admins and HR,
 and logging out and signing up as an applicant, you can simulate all the use cases of the system easily.