import argparse,os,sys,logging,tempfile
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description='Aden • Mapeador Contábil independente')
    parser.add_argument('--data-dir',default=str(Path(os.environ.get('LOCALAPPDATA',Path.home()))/'AdenMapeador'))
    parser.add_argument('--screenshot');parser.add_argument('--smoke-test',action='store_true')
    args=parser.parse_args()
    if args.screenshot or args.smoke_test:os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from PySide6.QtWidgets import QApplication,QMessageBox
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFontDatabase
    from aden.database import Database
    from aden.service import Service
    from aden.ui import MainWindow
    app=QApplication(sys.argv[:1]);app.setApplicationName('AdenMapeador');app.setOrganizationName('AdenContabilidade')
    # O plugin offscreen não enumera as fontes do Windows em alguns ambientes.
    if not QFontDatabase.families():
        for font in ('segoeui.ttf','segoeuib.ttf','seguisb.ttf'):
            path=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/font
            if path.exists():QFontDatabase.addApplicationFont(str(path))
    directory=Path(args.data_dir);directory.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(filename=directory/'aplicativo.log',level=logging.ERROR,encoding='utf-8')
    def on_error(kind,value,traceback):
        logging.error('Erro no aplicativo',exc_info=(kind,value,traceback))
        QMessageBox.warning(None,'Aden • Não foi possível concluir',str(value))
    sys.excepthook=on_error
    db=Database(directory);service=Service(db)
    if not service.companies():service.create_company('EMPRESA BETA DEMONSTRACAO LTDA')
    window=MainWindow(service);window.show()
    if args.screenshot or args.smoke_test:
        def finish():
            if args.screenshot:window.grab().save(args.screenshot)
            window.close();app.quit()
        QTimer.singleShot(600,finish)
    code=app.exec();db.engine.dispose();return code

if __name__=='__main__':sys.exit(main())
